import asyncio
import uuid
from pathlib import Path
from fastapi import HTTPException, UploadFile, status
from app.config import settings

ALLOWED_STUDENT_EXTENSIONS = {".pdf", ".doc", ".docx"}
ALLOWED_TEACHER_EXTENSIONS = {".pdf"}
MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB


def _validate_magic_bytes(ext: str, content: bytes) -> bool:
    if ext == ".pdf":
        return content.startswith(b"%PDF-")
    if ext == ".docx":
        return content.startswith(b"PK\x03\x04")
    if ext == ".doc":
        return content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
    return False


async def save_teacher_gabarito(file: UploadFile) -> Path:
    filename = (file.filename or "").strip()
    ext = Path(filename).suffix.lower()

    if ext not in ALLOWED_TEACHER_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O gabarito deve ser enviado obrigatoriamente em formato PDF (.pdf).",
        )

    content = await file.read()
    if len(content) == 0 or len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Arquivo inválido ou maior que o limite de 15 MB.",
        )

    if not _validate_magic_bytes(ext, content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conteúdo inválido: o arquivo não corresponde a um PDF legítimo.",
        )

    dest_dir = settings.UPLOAD_DIR / "gabaritos"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / f"{uuid.uuid4().hex}.pdf"
    dest_path.write_bytes(content)
    return dest_path


async def save_and_prepare_student_exam(file: UploadFile) -> tuple[str, Path]:
    filename = (file.filename or "").strip()
    ext = Path(filename).suffix.lower()

    if ext not in ALLOWED_STUDENT_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato não permitido! Envie apenas arquivos PDF (.pdf) ou Word (.doc, .docx).",
        )

    content = await file.read()
    if len(content) == 0 or len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Arquivo inválido ou maior que o limite de 15 MB.",
        )

    if not _validate_magic_bytes(ext, content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Arquivo corrompido ou falso: a assinatura interna não corresponde a {ext}.",
        )

    dest_dir = settings.UPLOAD_DIR / "provas"
    dest_dir.mkdir(parents=True, exist_ok=True)
    unique_stem = uuid.uuid4().hex
    raw_path = dest_dir / f"{unique_stem}{ext}"
    raw_path.write_bytes(content)

    if ext == ".pdf":
        return filename, raw_path

    # Converte .doc / .docx para PDF via LibreOffice Headless para análise visual completa
    process = await asyncio.create_subprocess_exec(
        "libreoffice",
        "--headless",
        "--convert-to",
        "pdf",
        "--outdir",
        str(dest_dir),
        str(raw_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await process.communicate()

    pdf_path = dest_dir / f"{unique_stem}.pdf"
    if process.returncode != 0 or not pdf_path.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Falha ao converter documento Word para PDF: {stderr.decode(errors='ignore')}",
        )

    return filename, pdf_path
