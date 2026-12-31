-- Roda uma vez, quando o banco do computador nasce. As permissões dele vêm na primeira migração
create role trilhei_api login password 'local-only';
