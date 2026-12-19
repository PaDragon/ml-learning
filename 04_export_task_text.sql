-- Тексты задач для нейросетевой части промежуточной аттестации 2.
-- Запускать из psql на сервере БД (путь к файлу — на сервере):
--   psql -h 127.0.0.1 -p 5433 -U admin -d develop_issues -f 04_export_task_text.sql
\copy (SELECT t.id AS task_id, t.title, t.description, tt.slug AS task_type, t.story_points, t.priority, p.code AS project_code, p.name AS project_name, p.description AS project_description FROM tasks t JOIN projects p ON p.id = t.project_id JOIN task_types tt ON tt.id = t.task_type_id ORDER BY t.id) TO '/home/pavel/develop_issues_tasks_text.csv' WITH CSV HEADER
