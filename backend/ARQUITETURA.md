# Arquitetura do BIOSAKA

```
Navegador (frontend/*.html + js/)
   │  fetch("/api/...") com Authorization: Bearer <JWT>
   ▼
frontend/servidor.py  (127.0.0.1:5173)
   │  filtra rotas, acrescenta X-API-Key lida do .env
   ▼
FastAPI  backend/app/main.py  (127.0.0.1:8000)
   │  rotas.py → servicos.py → motor/
   ▼
MySQL 8.4 em Docker  (127.0.0.1:3307, banco biosaka_v3_dev)
```

## Banco de dados

Modelo oficial de seis tabelas em `database/v3/01_cadastros.sql` e `02_medicoes.sql`,
com a coluna `houve_manejo` adicionada por `03_migracao_manejo.sql`.

```
usuarios ─1:N─ apiarios ─1:N─ colmeias ─1:N─ inspecoes      (observação humana)
                                  └────1:N─ series_dataset ─1:N─ leituras   (medição do CSV)
```

- Chaves estrangeiras `NOT NULL` com `ON DELETE RESTRICT`: nada é apagado em cascata.
- Restrições `UNIQUE`: telefone e e-mail do usuário, (apiario_id, codigo) da colmeia,
  código da série e (serie_id, linha_origem) da leitura, que impede importação duplicada.
- `CHECK`: tara não negativa e linha de origem válida.
- A importação preserva origem, checksum, linha do CSV, timestamp e texto numérico
  originais. Horários repetidos e pesos negativos são mantidos; unidade e fuso ficam na série.
- A API não cria, altera nem apaga tabelas. `GET /health` confere nomes e colunas.

## Backend (`backend/app/`)

| Arquivo | Responsabilidade |
| --- | --- |
| main.py | Cria a aplicação FastAPI, CORS e tratamento de erros do banco (409 e 503) |
| config.py | Lê `database/v3/.env` e valida a chave da API e o segredo JWT |
| banco.py | Modelos SQLAlchemy espelhando o SQL oficial e sessão do banco |
| schemas.py | Validação de entrada e saída com Pydantic |
| auth.py | Hash scrypt das senhas, emissão e validação do JWT (HS256, 30 min) |
| rotas.py | Endpoints REST de usuários, login, apiários, colmeias, inspeções, séries e diagnóstico |
| servicos.py | Busca leituras e inspeções no banco e orquestra o motor biológico |
| clima.py | Cliente Open-Meteo com cache em memória de 30 minutos |

### Segurança

- **Chave administrativa (`X-API-Key`)**: exigida em todas as rotas. Fica apenas no
  servidor (`.env` e `frontend/servidor.py`) e nunca chega ao navegador.
- **Login (JWT)**: `POST /auth/login` valida e-mail e senha e devolve um token assinado com
  emissor, audiência e expiração. Quando o pedido traz `Authorization: Bearer`, o token
  precisa ser válido. O proxy local exige o token em todas as rotas, exceto login e cadastro.
- **Senhas**: armazenadas somente como hash scrypt com salt aleatório e comparadas em tempo
  constante; nunca são devolvidas pela API.
- A chave é compartilhada e as listagens ainda não são filtradas pelo dono do token:
  é uma API de uso local, não uma solução multiusuário para a Internet.

## Motor biológico (`backend/app/motor/`)

```
leituras de peso ──► sinal.py ──► FeaturesSinal ──┐
inspeções (manejo) ───────────────────────────────┼──► regras.py ──► semaforo.py ──► DiagnosticoFinal
clima (Open-Meteo) ─── ContextoClima ─────────────┘
```

| Arquivo | Responsabilidade |
| --- | --- |
| tipos.py | Estruturas de dados (LeituraPura, FeaturesSinal, ContextoClima, ResultadoRegra, DiagnosticoFinal) e enums de semáforo, confiança e regra |
| sinal.py | Remove leituras inválidas, calcula o peso noturno médio (22h às 4h), variações de 24 h e 7 dias, reserva líquida (descontando a tara) e quedas abruptas |
| regras.py | Regras determinísticas: abertura segura, ponto de colheita (com dead-zone), risco de fome e enxameação (ignorando quedas com manejo registrado) |
| semaforo.py | Consolida as regras em cor final, confiança e frase em linguagem simples |

Sem dados suficientes, as regras entram em modo fail-safe (amarelo, confiança baixa) em vez
de afirmar algo sem base. A rota `GET /colmeias/{id}/diagnostico` usa por padrão a data da
última leitura da série. O clima ainda não é consultado pela rota, pois os apiários não
guardam coordenadas; a regra de abertura segura indica "dados climáticos insuficientes".

## Frontend (`frontend/`)

- HTML, CSS e JavaScript puro, sem framework. `js/api.js` centraliza as chamadas e envia o
  token; `js/auth.js` guarda o token no `sessionStorage`.
- `detalhes.html` mostra o semáforo, o gráfico de peso em Chart.js (7 dias, 30 dias e ano)
  e o histórico de inspeções, com cadastro de nova inspeção e marcação de manejo.
- `servidor.py` serve os arquivos estáticos e encaminha `/api/*` para a FastAPI, aceitando
  apenas Host e origem locais e uma lista fechada de rotas.

## Testes (`backend/tests/` e `frontend/tests/`)

Testes de unidade do motor, do clima e da autenticação rodam sem banco. Os testes de API e
serviços usam o MySQL real em um schema temporário criado com os mesmos scripts SQL e
removido ao final. Pendências conhecidas ficam em `test_pendencias_conhecidas.py` como
`xfail` estrito: quando uma delas for corrigida, o teste passa a falhar até a marca ser
removida.
