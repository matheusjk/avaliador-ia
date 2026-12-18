# Avaliador Educacional IA (FastAPI + PostgreSQL + Bootstrap 5.3 + Gemini Vision)

Sistema web assíncrono para correção automática de provas via **Gemini Vision API** com separação de perfis (**Professor/Admin** e **Aluno**), validação estrita de arquivos (`.pdf`, `.doc`, `.docx`) e geração de relatório pedagógico e plano de estudos exclusivo para o professor.


## Demonstração

<!-- <p align="center">
  <img src="./prints_tela/20261211230612.png" alt="" width="960" height="720" />
</p> -->

##

<p align="center">
  <img src="./prints_tela/20261211230632.png" alt=""width="960" height="720" />
</p>

##

<p align="center">
  <img src="./prints_tela/20261211230644.png" alt=""width="960" height="720" />
</p>

##

<p align="center">
  <img src="./prints_tela/20261211230655.png" alt="" width="960" height="720" />
</p>

##

<p align="center">
  <img src="./prints_tela/202612112354541.png" alt="" width="960" height="720" />
</p>


##

<p align="center">
  <img src="./prints_tela/202612112354542.png" alt="" width="960" height="720" />
</p>


##

<p align="center">
  <img src="./prints_tela/202612112354543.png" alt="" width="960" height="720" />
</p>


--

## Requisitos
- Docker e Docker Compose (Docker Desktop no Windows ou Docker Engine no Linux)
- Chave de API do Google Gemini (`GEMINI_API_KEY`)

## Como rodar (Windows e Linux)

1. Copie o arquivo de variáveis de ambiente:
   - **Linux / macOS:**
     ```bash
     cp .env.example .env
     ```
   - **Windows (PowerShell ou CMD):**
     ```cmd
     copy .env.example .env
     ```
2. Edite o arquivo `.env` e informe sua `GEMINI_API_KEY`.
3. Suba o ambiente com Docker Compose:
   ```bash
   docker compose up --build -d
   ```
4. Acesse no navegador: `http://localhost:8000`

## Contas de teste pré-criadas
- **Professor (Admin):** `professor@escola.com` / `prof123`
- **Aluno:** `aluno@escola.com` / `aluno123`


## Modelo do .env
- GEMINI_API_KEY=suaapikeyaqui
- GEMINI_MODEL=nomemodelo
- SECRET_KEY=suasecretgerada
- DATABASE_URL=postgresql+asyncpg://user:password@db:5432/nomedobancodedados
- POSTGRES_USER=user
- POSTGRES_PASSWORD=senha
- POSTGRES_DB=banco
