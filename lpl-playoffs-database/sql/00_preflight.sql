-- Run first in MySQL Workbench. Read-only checks; no server changes.
USE `lpl_playoffs`;
SELECT DATABASE() AS Selected_Database, VERSION() AS Server_Version,
       CURRENT_USER() AS Authenticated_Account, @@SESSION.sql_mode AS SQL_Mode;
-- This implementation targets MySQL 8.0.16+ with enforced CHECK constraints.
-- If VERSION() reports MariaDB or an older MySQL, review compatibility first.
SHOW GRANTS;
SHOW FULL TABLES;
-- Existing tables/views are listed for review only. No deletion is automated.
SELECT TABLE_NAME, TABLE_TYPE
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE()
ORDER BY TABLE_TYPE, TABLE_NAME;
