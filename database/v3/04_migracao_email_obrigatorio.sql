-- Migracao: e-mail passa a ser obrigatorio (o login e feito por e-mail).
-- Para bancos criados antes desta mudanca; em volume novo, 01_cadastros.sql ja cria NOT NULL.
-- Nao apaga dados. Rodar uma unica vez (PowerShell, na raiz do repositorio):
--   Get-Content database/v3/04_migracao_email_obrigatorio.sql | docker exec -i biosaka-v3-mysql-1 sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" biosaka_v3_dev'

-- 1. Conta tecnica do importador do dataset (bloqueada para login).
UPDATE usuarios
   SET email = 'dataset.beehive@biosaka.local'
 WHERE telefone = '+9990000000000' AND email IS NULL;

-- 2. Qualquer outra conta antiga sem e-mail recebe um endereco provisorio unico,
--    que o apicultor deve trocar depois. Sem isso o ALTER abaixo falharia.
UPDATE usuarios
   SET email = CONCAT('sem-email-', id, '@biosaka.local')
 WHERE email IS NULL;

-- 3. Torna a coluna obrigatoria (a unicidade uq_usuarios_email continua valendo).
ALTER TABLE usuarios
    MODIFY email VARCHAR(254) NOT NULL COMMENT 'Usado no login; unico';
