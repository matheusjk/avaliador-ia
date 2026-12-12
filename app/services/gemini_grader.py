from pathlib import Path
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from app.config import settings


class AnaliseQuestao(BaseModel):
    questao: str = Field(description="Identificação da questão ou tópico avaliado")
    status: str = Field(description="Acertou, Parcial ou Errou")
    resposta_aluno: str = Field(description="Resumo objetivo do que o aluno respondeu")
    onde_melhorar: str = Field(description="Ponto específico onde o aluno falhou ou pode evoluir")
    abordagem_didatica: str = Field(
        description="Explicação didática clara de como o professor pode ensinar esse conceito novamente"
    )


class PlanoPedagogico(BaseModel):
    nivel_prioridade: str = Field(
        description="Urgente (Recuperação Intensiva) para nota < 5, Moderada para 5 a 6.9, ou Aprofundamento para >= 7"
    )
    objetivos_aprendizagem: list[str] = Field(description="Objetivos claros de recuperação/melhoria")
    atividades_sala_aula: list[str] = Field(
        description="Atividades práticas e dinâmicas para aplicar diretamente em sala de aula"
    )
    estrategia_didatica: str = Field(
        description="Metodologia recomendada para o professor conduzir o reforço com este aluno"
    )
    cronograma_sugerido: list[str] = Field(
        description="Plano passo a passo (ex: Semana 1, Semana 2) para acompanhar a evolução"
    )


class ResultadoAvaliacao(BaseModel):
    nota: float = Field(ge=0.0, le=10.0, description="Nota final do aluno entre 0.0 e 10.0")
    resumo_geral: str = Field(description="Síntese pedagógica do desempenho do aluno")
    analise_pontos: list[AnaliseQuestao] = Field(
        description="Análise detalhada ponto a ponto das questões da prova"
    )
    plano_pedagogico: PlanoPedagogico = Field(
        description="Plano de melhoria de estudos para ser aplicado em sala de aula"
    )


async def avaliar_prova_com_gemini(
    gabarito_pdf_path: Path,
    prova_aluno_pdf_path: Path,
    titulo_prova: str,
    disciplina: str,
) -> ResultadoAvaliacao:
    client = genai.Client(api_key=settings.GEMINI_API_KEY)

    gabarito_bytes = gabarito_pdf_path.read_bytes()
    prova_bytes = prova_aluno_pdf_path.read_bytes()

    prompt = f"""
Você é um avaliador educacional e especialista em pedagogia.
Disciplina: {disciplina}
Avaliação: {titulo_prova}

Você recebeu DOIS arquivos PDF anexados em ordem:
1) PRIMEIRO PDF: Gabarito oficial enviado pelo professor.
2) SEGUNDO PDF: Prova preenchida enviada pelo aluno (pode conter texto digitado, marcações ou escrita à mão).

TAREFA:
1. Compare visualmente e semanticamente cada questão da prova do aluno com o gabarito oficial.
2. Calcule uma nota justa de 0.0 (pior nota) a 10.0 (nota máxima), arredondada para 1 casa decimal.
3. Gere um resumo geral claro para o professor.
4. Para cada questão ou tópico, aponte o status (Acertou, Parcial ou Errou), o que o aluno respondeu, exatamente onde pode melhorar e uma explicação didática útil para o professor trabalhar com ele.
5. Crie um Plano de Melhoria de Estudos prático para ser aplicado em sala de aula.
   - ATENÇÃO: Se a nota for menor que 5.0, classifique `nivel_prioridade` como "Urgente (Recuperação Intensiva)" e estruture um plano pedagógico completo de recuperação passo a passo para resgatar os fundamentos que o aluno não dominou.

Responda estritamente em Português do Brasil seguindo o schema JSON solicitado.
"""

    response = await client.aio.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=[
            types.Part.from_bytes(data=gabarito_bytes, mime_type="application/pdf"),
            types.Part.from_bytes(data=prova_bytes, mime_type="application/pdf"),
            prompt,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ResultadoAvaliacao,
            temperature=0.2,
        ),
    )

    resultado = ResultadoAvaliacao.model_validate_json(response.text)
    resultado.nota = round(max(0.0, min(10.0, resultado.nota)), 1)
    return resultado
