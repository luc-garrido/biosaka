# BIOSAKA

Plataforma Web de predição, gestão e monitoramento de colmeias. O apicultor cadastra
apiários e colmeias, registra inspeções e recebe um diagnóstico em semáforo
(verde, amarelo, vermelho) calculado a partir da série histórica de peso da colmeia.

Projeto de extensão do componente Bancos de Dados Relacionais (PUC-Campinas, 2º semestre
de 2026), desenvolvido com o apicultor Daniel Cândido da Silva (Pires do Rio - GO).

## Visão geral

| Camada | Tecnologia | Pasta |
| --- | --- | --- |
| Banco de dados | MySQL 8.4 em Docker, 6 tabelas | `database/v3/` |
| API | Python, FastAPI, SQLAlchemy, Pydantic, PyJWT | `backend/app/` |
| Motor de diagnóstico | Regras determinísticas e explicáveis | `backend/app/motor/` |
| Interface | HTML, CSS e JavaScript puro, Chart.js | `frontend/` |
| Servidor local da interface | Python (proxy para a API) | `frontend/servidor.py` |

Detalhes da arquitetura em [backend/ARQUITETURA.md](backend/ARQUITETURA.md).

## Modelo de dados

| Tabela | Conteúdo |
| --- | --- |
| usuarios | Nome, telefone único, e-mail único obrigatório (usado no login) e hash scrypt da senha |
| apiarios | Locais pertencentes a um usuário |
| colmeias | Código único por apiário, situação, dados da rainha e tara opcional |
| inspecoes | Observações manuais, campos "não avaliado" explícitos e indicação de manejo (`houve_manejo`) |
| series_dataset | Origem, métrica, unidade, fuso e checksum SHA-256 do CSV |
| leituras | Valores e timestamps originais, sem eliminar horários repetidos |

Relacionamentos: usuarios 1:N apiarios 1:N colmeias; colmeias 1:N inspecoes;
colmeias 1:N series_dataset 1:N leituras. Todas as chaves estrangeiras são
`NOT NULL` com `ON DELETE RESTRICT`.

![DER do BioSaka](docs/der.png)

Scripts SQL:

- `database/v3/01_cadastros.sql`: usuarios, apiarios, colmeias e inspecoes.
- `database/v3/02_medicoes.sql`: series_dataset e leituras.
- `database/v3/03_migracao_manejo.sql`: adiciona `houve_manejo` em bancos criados antes dessa coluna.
- `database/v3/04_migracao_email_obrigatorio.sql`: torna o e-mail obrigatório em bancos criados antes dessa regra.
- `database/v3/dados_demo.py`: cria a conta, o apiário, as colmeias e as inspeções de demonstração.

Os scripts 01 e 02 rodam automaticamente apenas quando o volume do Docker está vazio.
O backend não executa `create_all` nem migrações automáticas.

## Executar localmente

Requisitos: Python 3.11+, Docker Desktop ativo, Node.js 18+ (apenas para o teste da
interface) e porta 3307 disponível. A partir da raiz do repositório:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
Copy-Item database/v3/.env.example database/v3/.env
```

Preencha o `database/v3/.env` com valores aleatórios e diferentes entre si:

| Variável | Uso |
| --- | --- |
| BIOSAKA_DB_PASSWORD | Senha do usuário `biosaka` no MySQL |
| BIOSAKA_DB_ROOT_PASSWORD | Senha do root do MySQL (usada pelo Docker e pelos testes) |
| BIOSAKA_API_TOKEN | Chave administrativa da API, com pelo menos 32 caracteres |
| BIOSAKA_JWT_SECRET | Segredo de assinatura dos tokens JWT, com pelo menos 32 caracteres e diferente da chave da API |

Nunca publique o arquivo `.env` (ele está no `.gitignore`).

### 1. Banco de dados

```powershell
docker compose -f database/v3/compose.yaml up -d --wait
```

Conexão padrão: `127.0.0.1:3307`, banco `biosaka_v3_dev`, usuário `biosaka`. Host, porta,
nome e usuário podem ser alterados por `BIOSAKA_DB_HOST`, `BIOSAKA_DB_PORT`,
`BIOSAKA_DB_NAME` e `BIOSAKA_DB_USER`.

Para atualizar um banco criado antes dessas mudanças, rode cada migração uma única vez:

```powershell
Get-Content database/v3/03_migracao_manejo.sql | docker exec -i biosaka-v3-mysql-1 sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" biosaka_v3_dev'
Get-Content database/v3/04_migracao_email_obrigatorio.sql | docker exec -i biosaka-v3-mysql-1 sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" biosaka_v3_dev'
```

Não execute `docker compose down -v`: isso apaga o volume e os dados importados.

### 2. Importar o dataset

Fonte: [Beehive Metrics (Kaggle)](https://www.kaggle.com/datasets/se18m502/bee-hive-metrics).
Baixe o ZIP e coloque em `data/raw/beehive-metrics.zip` (ignorado pelo Git).

```powershell
.venv/Scripts/python.exe database/v3/importar_peso.py --validar-apenas
.venv/Scripts/python.exe database/v3/importar_peso.py
```

A importação usa `weight_2017.csv` (kg, Würzburg, 2017; fuso não informado pela fonte),
cria uma conta técnica bloqueada para login e a colmeia `WURZBURG-2017`.
Resultado da carga: 524.110 leituras, 507 pesos negativos preservados para revisão e
60 horários repetidos preservados. Reimportar o mesmo arquivo não duplica linhas;
um arquivo com checksum diferente é rejeitado.

### Dados de demonstração

Depois da importação, crie a conta e os cadastros usados na apresentação
(apiário Sítio Boa Vista, colmeias COL-001 a COL-003 e três inspeções, uma com manejo):

```powershell
.venv/Scripts/python.exe database/v3/dados_demo.py --senha "escolha-uma-senha"
```

O script não duplica registros se for executado de novo e não altera o dataset.
A senha só é usada quando a conta é criada; ela não fica gravada no repositório. Consultas de conferência em
`database/v3/ver_peso_no_workbench.sql` e `database/v3/consultas.sql`.

### 3. API

```powershell
.venv/Scripts/python.exe -m uvicorn backend.app.main:site --host 127.0.0.1 --port 8000
```

Documentação interativa em http://127.0.0.1:8000/docs. Clique em **Authorize** e informe o
`BIOSAKA_API_TOKEN` (cabeçalho `X-API-Key`). `GET /health` confere a conexão e a estrutura
das seis tabelas.

### 4. Interface

Em outro terminal, na raiz do repositório:

```powershell
.venv/Scripts/python.exe frontend/servidor.py
```

Acesse http://127.0.0.1:5173. Use sempre o `frontend/servidor.py`: o `http.server` comum
não encaminha as chamadas `/api`.

## Endpoints

Todas as rotas exigem a chave administrativa (`X-API-Key`). Quando o pedido traz
`Authorization: Bearer`, o token também precisa ser válido (senão, HTTP 401).

| Método e rota | Descrição |
| --- | --- |
| GET /health | Conexão e estrutura do banco |
| POST /usuarios, GET /usuarios | Cadastro e consulta, sem expor senha ou hash |
| POST /auth/login | E-mail e senha; devolve token JWT (30 min) e dados públicos do usuário |
| POST/GET /apiarios, PUT/DELETE /apiarios/{id} | Apiários |
| POST/GET /colmeias, GET/PUT/DELETE /colmeias/{id} | Colmeias |
| GET /colmeias/{id}/diagnostico | Executa o motor biológico e devolve o semáforo com as regras avaliadas |
| POST/GET /inspecoes, PUT/DELETE /inspecoes/{id} | Inspeções, incluindo `houve_manejo` |
| GET /series?colmeia_id={id} | Séries de medição da colmeia |
| GET /series/{id}/leituras | Leituras paginadas, com filtros `inicio`, `fim`, `limite` e `offset` |

Regras gerais:

- Listagens têm limite padrão de 100 registros, máximo de 1000, e aceitam `offset`.
- Datas são inclusivas e interpretadas no horário original da fonte; filtros com fuso
  são rejeitados enquanto o fuso do dataset for desconhecido.
- Decimais são enviados como strings no JSON para conservar a precisão.
- `PUT` substitui os campos editáveis do registro e não permite transferir a propriedade.
- `DELETE` é bloqueado com HTTP 409 quando há dependentes; para uma colmeia com histórico,
  prefira `situacao=inativa`.
- As leituras são somente consulta na API: chegam pelo importador e nunca são sobrescritas.

## Diagnóstico biológico

`GET /colmeias/{id}/diagnostico` busca as leituras de peso da colmeia e as inspeções
recentes e executa o motor em `backend/app/motor/`:

1. **sinal.py** limpa leituras inválidas, calcula o peso noturno médio (22h às 4h, quando a
   colmeia está estável), as variações de 24 horas e 7 dias, a reserva líquida (descontando
   a tara) e detecta quedas abruptas.
2. **regras.py** avalia quatro regras: abertura segura, ponto de colheita, risco de fome e
   enxameação. Uma inspeção recente com `houve_manejo` evita falso alerta de enxameação.
3. **semaforo.py** consolida as regras em uma cor final, um nível de confiança e uma frase
   em linguagem simples para o apicultor.

Sem `data_referencia`, o diagnóstico usa a última leitura da série (o dataset é de 2017).
O cliente de clima (`clima.py`, Open-Meteo com cache de 30 minutos) está pronto e testado,
mas ainda não é chamado pela rota porque os apiários não guardam latitude e longitude;
por isso a regra de abertura segura fica amarela, com confiança baixa ("dados climáticos
insuficientes").

## Interface

| Página | Função |
| --- | --- |
| index.html, sobre.html, como-funciona.html | Apresentação do projeto |
| cadastro.html | Criação de conta (`POST /usuarios`) |
| login.html | Login com JWT; o token fica no `sessionStorage` e é apagado ao fechar a aba |
| colmeias.html | Lista, cadastra, desativa, reativa e exclui colmeias (exclusão só sem histórico) e cria apiários |
| detalhes.html | Diagnóstico em semáforo, gráfico de peso (7 dias, 30 dias e ano) e inspeções |
| suporte.html | Ajuda e contato |

O `frontend/servidor.py` escuta somente em `127.0.0.1:5173`, rejeita Host e origem
externos, encaminha apenas as rotas usadas pela interface e acrescenta a chave
administrativa no servidor. A chave nunca chega ao JavaScript nem ao navegador.
Fora do login e do cadastro, todo pedido exige o token JWT.

## Testes

```powershell
.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
.venv/Scripts/python.exe -m pytest backend/tests -q
node --test frontend/tests/colmeias.test.cjs
```

Os testes de backend precisam do Docker com o MySQL ativo e do `database/v3/.env`
preenchido. Eles criam um schema temporário `biosaka_test_<identificador>` com os mesmos
scripts SQL e o removem ao final; o banco `biosaka_v3_dev` e o dataset não são alterados.

| Arquivo | Cobertura |
| --- | --- |
| test_motor.py | Sinal, regras, semáforo, histórico, manejo e clima |
| test_clima.py | Cliente Open-Meteo e cache |
| test_auth.py | Hash scrypt, login e validação do JWT |
| test_api_mysql.py, test_servicos_mysql.py | Rotas e serviços no MySQL real |
| test_servidor_local.py | Regras de segurança do proxy local |
| test_pendencias_conhecidas.py | Pendências documentadas como `xfail` estrito |
| frontend/tests/colmeias.test.cjs | Tela de colmeias |

## Limitações conhecidas

- A API é administrativa e de uso local: a chave compartilhada dá acesso a todos os
  registros, e as listagens ainda não são restritas ao dono do token.
- O clima não entra no diagnóstico enquanto os apiários não guardarem coordenadas.
- Sem leituras suficientes da balança, a frase final ainda pode mencionar enchimento de
  melgueira (registrado em `test_pendencias_conhecidas.py`).
- Os dados de peso vêm de um dataset histórico; não há integração com sensores ou
  hardware nem envio de notificações.

## Equipe

- Bruno De Souza: front-end
- Lucas Rosário Gomes: front-end
- Henrique Fernandes Silvestre: back-end e motor biológico
- Igor Heizo Miyashita: back-end e autenticação
- Lucas Monteiro Garrido: banco de dados, integração front-end e API, repositório e documentação
- Lean Gabriel Telles Silva: banco de dados, testes e conceitos do front-end 

Orientação: Prof. Felipe Cavalaro.

## Licença

Ver [LICENSE](LICENSE).
