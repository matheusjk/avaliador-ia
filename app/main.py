from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlencode

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.middleware.sessions import SessionMiddleware

from app.auth import get_current_user, hash_password, require_role, verify_password
from app.config import settings
from app.database import AsyncSessionLocal, Base, engine, get_db
from app.models import Exam, Submission, User
from app.services.file_handler import save_and_prepare_student_exam, save_teacher_gabarito
from app.services.gemini_grader import avaliar_prova_com_gemini


def _redirect(path: str, **params: str) -> RedirectResponse:
    query = urlencode(params)
    url = f"{path}?{query}" if query else path
    return RedirectResponse(url, status_code=status.HTTP_303_SEE_OTHER)


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Cria contas padrão de demonstração se o banco estiver vazio
    async with AsyncSessionLocal() as db:
        existing = await db.execute(select(User).limit(1))
        if not existing.scalar_one_or_none():
            db.add_all(
                [
                    User(
                        nome="Prof. Carlos Silva (Admin)",
                        email="professor@escola.com",
                        password_hash=hash_password("prof123"),
                        role="professor",
                    ),
                    User(
                        nome="Ana Souza (Aluna)",
                        email="aluno@escola.com",
                        password_hash=hash_password("aluno123"),
                        role="aluno",
                    ),
                ]
            )
            await db.commit()
    yield


app = FastAPI(title="Avaliador Educacional IA", lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY, max_age=86400)
templates = Jinja2Templates(directory="app/templates")


@app.get("/", response_class=HTMLResponse)
async def root(request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user:
        return _redirect("/login")
    destino = "/professor" if user.role == "professor" else "/aluno"
    return _redirect(destino)


# -------------------- AUTENTICAÇÃO --------------------

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, erro: str | None = None, sucesso: str | None = None):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"erro": erro, "sucesso": sucesso},
    )


@app.post("/login")
async def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.email == email.strip().lower()))
    user = result.scalar_one_or_none()

    if not user or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"erro": "E-mail ou senha inválidos."},
            status_code=400,
        )

    request.session["user_id"] = user.id
    request.session["user_role"] = user.role
    destino = "/professor" if user.role == "professor" else "/aluno"
    return _redirect(destino)


@app.post("/register")
async def register_submit(
    request: Request,
    nome: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    role: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    if role not in {"aluno", "professor"}:
        raise HTTPException(status_code=400, detail="Perfil inválido.")

    email_norm = email.strip().lower()
    exists = await db.execute(select(User).where(User.email == email_norm))
    if exists.scalar_one_or_none():
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"erro": "Este e-mail já está cadastrado."},
            status_code=400,
        )

    new_user = User(
        nome=nome.strip(),
        email=email_norm,
        password_hash=hash_password(password),
        role=role,
    )
    db.add(new_user)
    await db.commit()
    return _redirect("/login", sucesso="Conta criada com sucesso! Faça login.")


@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return _redirect("/login")


# -------------------- PAINEL DO PROFESSOR (ADMIN) --------------------

@app.get("/professor", response_class=HTMLResponse)
async def professor_dashboard(
    request: Request,
    msg: str | None = None,
    erro: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    user = await require_role(request, db, "professor")

    exams_res = await db.execute(select(Exam).order_by(Exam.created_at.desc()))
    exams = exams_res.scalars().all()

    subs_res = await db.execute(
        select(Submission)
        .options(selectinload(Submission.aluno), selectinload(Submission.exam))
        .order_by(Submission.created_at.desc())
    )
    submissions = subs_res.scalars().all()
    total_alerta = sum(1 for s in submissions if s.alerta_abaixo_de_5)

    return templates.TemplateResponse(
        request=request,
        name="professor.html",
        context={
            "user": user,
            "exams": exams,
            "submissions": submissions,
            "total_alerta": total_alerta,
            "msg": msg,
            "erro": erro,
        },
    )


@app.post("/professor/gabarito")
async def upload_gabarito(
    request: Request,
    titulo: str = Form(...),
    disciplina: str = Form(...),
    gabarito: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    user = await require_role(request, db, "professor")

    try:
        saved_path = await save_teacher_gabarito(gabarito)
    except HTTPException as exc:
        return _redirect("/professor", erro=str(exc.detail))

    exam = Exam(
        titulo=titulo.strip(),
        disciplina=disciplina.strip(),
        gabarito_path=str(saved_path),
        professor_id=user.id,
    )
    db.add(exam)
    await db.commit()

    return _redirect("/professor", msg="Gabarito cadastrado com sucesso!")


@app.get("/professor/relatorio/{submission_id}", response_class=HTMLResponse)
async def professor_report(
    submission_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    # Rota protegida: apenas perfil "professor" acessa o relatório e plano pedagógico
    user = await require_role(request, db, "professor")

    res = await db.execute(
        select(Submission)
        .options(selectinload(Submission.aluno), selectinload(Submission.exam))
        .where(Submission.id == submission_id)
    )
    submission = res.scalar_one_or_none()
    if not submission:
        raise HTTPException(status_code=404, detail="Avaliação não encontrada.")

    return templates.TemplateResponse(
        request=request,
        name="report.html",
        context={"user": user, "submission": submission},
    )


# -------------------- PAINEL DO ALUNO --------------------

@app.get("/aluno", response_class=HTMLResponse)
async def aluno_dashboard(
    request: Request,
    msg: str | None = None,
    erro: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    user = await require_role(request, db, "aluno")

    exams_res = await db.execute(select(Exam).order_by(Exam.created_at.desc()))
    exams = exams_res.scalars().all()

    subs_res = await db.execute(
        select(Submission)
        .options(selectinload(Submission.exam))
        .where(Submission.aluno_id == user.id)
        .order_by(Submission.created_at.desc())
    )
    # Envia ao template do aluno APENAS dados básicos e a nota (nunca o relatório pedagógico)
    minhas_notas = [
        {
            "prova": s.exam.titulo,
            "disciplina": s.exam.disciplina,
            "arquivo": s.arquivo_original_nome,
            "nota": s.nota,
            "data": s.created_at,
        }
        for s in subs_res.scalars().all()
    ]

    return templates.TemplateResponse(
        request=request,
        name="aluno.html",
        context={
            "user": user,
            "exams": exams,
            "minhas_notas": minhas_notas,
            "msg": msg,
            "erro": erro,
        },
    )


@app.post("/aluno/enviar-prova")
async def upload_prova_aluno(
    request: Request,
    exam_id: int = Form(...),
    prova: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    user = await require_role(request, db, "aluno")

    exam_res = await db.execute(select(Exam).where(Exam.id == exam_id))
    exam = exam_res.scalar_one_or_none()
    if not exam:
        return _redirect("/aluno", erro="Prova selecionada não encontrada.")

    try:
        original_name, pdf_path = await save_and_prepare_student_exam(prova)
        gabarito_path = Path(exam.gabarito_path)
        resultado = await avaliar_prova_com_gemini(
            gabarito_pdf_path=gabarito_path,
            prova_aluno_pdf_path=pdf_path,
            titulo_prova=exam.titulo,
            disciplina=exam.disciplina,
        )
    except HTTPException as exc:
        return _redirect("/aluno", erro=str(exc.detail))
    except Exception as exc:
        return _redirect("/aluno", erro=f"Erro ao corrigir prova com a IA: {str(exc)[:120]}")

    submission = Submission(
        exam_id=exam.id,
        aluno_id=user.id,
        arquivo_original_nome=original_name,
        arquivo_pdf_path=str(pdf_path),
        nota=resultado.nota,
        resumo_geral=resultado.resumo_geral,
        analise_pontos=[item.model_dump() for item in resultado.analise_pontos],
        plano_pedagogico=resultado.plano_pedagogico.model_dump(),
        alerta_abaixo_de_5=resultado.nota < 5.0,
    )
    db.add(submission)
    await db.commit()

    return _redirect("/aluno", msg=f"Prova corrigida! Sua nota foi {resultado.nota:.1f} de 10.0.")
