from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # "professor" ou "aluno"
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Exam(Base):
    __tablename__ = "exams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    titulo: Mapped[str] = mapped_column(String(200), nullable=False)
    disciplina: Mapped[str] = mapped_column(String(120), nullable=False)
    gabarito_path: Mapped[str] = mapped_column(String(500), nullable=False)
    professor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    professor: Mapped["User"] = relationship("User")
    submissions: Mapped[list["Submission"]] = relationship("Submission", back_populates="exam")


class Submission(Base):
    __tablename__ = "submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), nullable=False)
    aluno_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    arquivo_original_nome: Mapped[str] = mapped_column(String(255), nullable=False)
    arquivo_pdf_path: Mapped[str] = mapped_column(String(500), nullable=False)

    # Visível para professor e aluno
    nota: Mapped[float] = mapped_column(Float, nullable=False)

    # Visível EXCLUSIVAMENTE para o professor
    resumo_geral: Mapped[str] = mapped_column(Text, nullable=False)
    analise_pontos: Mapped[list] = mapped_column(JSON, nullable=False)
    plano_pedagogico: Mapped[dict] = mapped_column(JSON, nullable=False)
    alerta_abaixo_de_5: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    exam: Mapped["Exam"] = relationship("Exam", back_populates="submissions")
    aluno: Mapped["User"] = relationship("User")
