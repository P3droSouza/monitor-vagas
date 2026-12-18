# Monitor de Vagas

Um robô que roda todo dia no GitHub Actions, procura vagas de **estágio e júnior** em backend, web,
DevOps/infra e automação em mais de 15 fontes, descarta o que não serve, dá uma nota por regras e
manda **um e-mail-resumo** com as vagas novas, organizadas por prioridade de localização:

1. 🌎 remoto no exterior
2. 🇧🇷 remoto no Brasil
3. 🏢 híbrido em Salvador
4. 📍 presencial em Salvador

Custo zero: só APIs, feeds e alertas gratuitos, sem IA e sem raspagem de sites.

## Como funciona

```
GitHub Actions (todo dia às 07:00 de Brasília)
  │
  ├─ 1. Coletar       → cada fonte devolve uma lista de vagas
  ├─ 2. Normalizar    → formato único (título, empresa, local, modalidade, salário, link, descrição, fonte)
  ├─ 3. Deduplicar    → contra vagas já vistas e entre fontes
  ├─ 4. Filtro duro   → descarta nível acima de júnior, suporte, local fora do perfil, salário < R$ 1.000, idioma
  ├─ 5. Nota          → regras de 0 a 100, grupo de localização, motivos e alertas
  ├─ 6. Montar e-mail → seções por localização, ordem por nota (nota mínima 35, até 40 vagas)
  ├─ 7. Enviar        → Gmail (SMTP), para você mesmo
  └─ 8. Salvar estado → data/estado.json com as vagas vistas, commit feito pelo workflow
```

Se uma fonte falha (fora do ar, formato mudou, sem chave), as outras seguem e o rodapé do e-mail
avisa. Se o envio do e-mail falha, o estado não é salvo e as vagas voltam no dia seguinte.

## Fontes

| Fonte | Canal | Chave | Atribuição / termos |
|---|---|---|---|
| Remotive | API JSON | — | link para a vaga no Remotive + "via remotive"; no máx. 4 consultas/dia (usamos 2) |
| Himalayas | API JSON | — | link `applicationLink` sem alteração + "via himalayas" |
| Jobicy | API JSON | — | creditar a Jobicy com link para a vaga |
| Remote OK | API JSON | — | link para a vaga no Remote OK + menção como fonte |
| We Work Remotely | RSS oficial por categoria | — | link para a vaga |
| Arbeitnow | API JSON (só vagas remotas) | — | link para a vaga |
| Hacker News "Who is hiring?" | API pública (Algolia) | — | link para o comentário |
| Repositórios do GitHub (`backend-br/vagas`, `frontendbr/vagas`, `devfsa/vagas`) | API de issues | `GITHUB_TOKEN` (automático no Actions) | link para a issue |
| Páginas de carreira: Greenhouse, Lever, Ashby | APIs públicas de vagas | — | link para a vaga na página da empresa |
| JSearch (Google for Jobs) | RapidAPI | `RAPIDAPI_KEY` | — |
| Adzuna | API oficial | `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | "via adzuna" com link |
| Jooble | API REST | `JOOBLE_KEY` | desligada por padrão (ver cotas) |
| Careerjet | API de parceiros v4 | `CAREERJET_KEY` | link para a vaga |
| Alertas do LinkedIn, Indeed e Glassdoor | Gmail (IMAP, só leitura) | `GMAIL_USUARIO`, `GMAIL_SENHA_APP` | link para a vaga, sem rastreio |

O e-mail sempre mostra "via &lt;fonte&gt;" ao lado do link original.

**Fora da lista:** LinkedIn, Indeed e Glassdoor não têm API aberta e proíbem raspagem, por isso
entram só pelos e-mails de alerta. A Gupy não tem mais nenhum canal público.

### Cotas dos agregadores (configuradas no `perfil.yaml`)

| Fonte | Cota gratuita | Uso configurado |
|---|---|---|
| JSearch | 200 consultas/mês (a OpenWeb Ninja cita 100) | 6 consultas × seg e qui ≈ 52/mês |
| Adzuna | limites padrão da chave grátis (conferir na sua conta) | 4 buscas/dia ≈ 120/mês |
| Jooble | pode ser vitalícia (não confirmado) | desligada; ligue só depois de conferir a cota em jooble.org/api/about |
| Careerjet | definida no contrato de parceiro | 4 buscas/dia |

## Como a nota funciona

| Critério | Pontos |
|---|---|
| Área (backend, DevOps, infra, automação, web…) | +20 |
| Nível (estágio, júnior, trainee, entry level…) | +10 |
| Cada habilidade principal (Python, Java/Spring Boot, PostgreSQL, Docker, Linux, Nginx) | +8 (máx. 32) |
| Cada habilidade bônus (JavaScript, n8n, Segurança, Cloudflare, Shell, SQL, Git, REST) | +3 (máx. 12) |
| Localização: remoto exterior / remoto Brasil / híbrido Salvador / presencial Salvador | +26 / +20 / +12 / +6 |
| Pede mais de 2 anos de experiência | −25 |
| Tecnologia fora do perfil (PHP, .NET, C#, mobile…) | −20 |

A nota fica entre 0 e 100. Cada vaga mostra o que somou (✅), o que tirou (➖) e alertas (⚠️):
formatura exigida depois de 06/2027, salário não informado, inglês fluente, contrato PJ/contractor
e vaga sem descrição (caso dos alertas por e-mail).

Tudo isso (termos, pesos, listas de tecnologia, cidade) fica no `perfil.yaml`.

## Configuração (uma vez só)

1. Crie o repositório público `monitor-vagas` no GitHub e envie este código.
2. No Gmail, ative a verificação em duas etapas e gere uma **senha de app**
   (Conta Google → Segurança → Senhas de app).
3. Em **Settings → Secrets and variables → Actions**, cadastre:
   - `GMAIL_USUARIO`: seu Gmail
   - `GMAIL_SENHA_APP`: a senha de app
   - `EMAIL_DESTINO` (opcional): para onde mandar o resumo; sem ele, vai para o `GMAIL_USUARIO`
   - Chaves dos agregadores, quando tiver: `RAPIDAPI_KEY`, `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`,
     `JOOBLE_KEY`, `CAREERJET_KEY`. Pode ser aos poucos: fonte sem chave é só pulada e aparece no rodapé.
4. Crie os alertas de vaga, com frequência **diária** e envio por **e-mail** para o mesmo Gmail:
   - LinkedIn: "Junior Backend Developer" (remoto, mundo todo), "Junior DevOps Engineer" (remoto, mundo todo),
     "Junior Python Developer" (remoto, mundo todo), "Estágio Desenvolvimento" (remoto, Brasil),
     "Desenvolvedor Júnior Backend" (remoto, Brasil), "Estágio DevOps" (Brasil),
     "Desenvolvedor" em Salvador, BA (estágio e júnior, híbrido e presencial)
   - As mesmas buscas como alertas no Indeed e no Glassdoor.
5. Em **Actions → diario → Run workflow**, rode uma vez à mão. Confira se o e-mail chegou e se
   apareceu um commit `estado: AAAA-MM-DD`.

### Acrescentar empresas (Greenhouse, Lever, Ashby)

Abra a página de vagas da empresa e copie o último trecho da URL para a lista certa em
`fontes.ats.extra.empresas` do `perfil.yaml`:

| Página de vagas | Entrada |
|---|---|
| `boards.greenhouse.io/nubank` ou `job-boards.greenhouse.io/nubank` | `greenhouse: [..., nubank]` |
| `jobs.lever.co/jobgether` | `lever: [..., jobgether]` |
| `jobs.ashbyhq.com/n8n` | `ashby: [..., n8n]` |

Dessas páginas só entram vagas cujo título tenha um termo de área ou de nível do perfil.
Empresa que não existe mais é pulada sem derrubar nada.

### Ligar, desligar e espaçar fontes

Cada fonte em `fontes:` aceita `ativa: false`, `dias_semana: [0, 3]` (0 = segunda) e `buscas: [...]`.

## Rodar no seu computador

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
python -m pytest
python -m monitor_vagas.main --simular
```

`--simular` coleta de verdade, mas não manda e-mail nem salva o estado: grava o resumo em
`saida/resumo.html` e `saida/resumo.txt`. Para testar as fontes com chave, defina as variáveis de
ambiente antes (por exemplo `$env:RAPIDAPI_KEY = "..."` no PowerShell).

## Estrutura

```
src/monitor_vagas/
  modelos.py · perfil.py · texto.py · salario.py · localizacao.py · alertas.py
  filtro.py · avaliador.py · dedup.py · estado.py · email_resumo.py · main.py
  fontes/   uma fonte por arquivo + registro.py
  templates/ resumo.html.j2 · resumo.txt.j2
tests/      um teste por módulo, fixtures/ com amostras anonimizadas
.github/workflows/  testes.yml (a cada push) · diario.yml (todo dia 07:00)
```
