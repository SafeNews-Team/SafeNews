-- Read-only: run before migration and share results with the team.
SELECT table_name,column_name,data_type,is_nullable,column_default,is_generated,generation_expression
FROM information_schema.columns WHERE table_schema='public' AND table_name IN ('users','articles','personalized_feed','reading_history','article_feedback','article_rewrites','worker_locks') ORDER BY table_name,ordinal_position;
SELECT conrelid::regclass AS table_name,conname,pg_get_constraintdef(oid) AS definition FROM pg_constraint WHERE connamespace='public'::regnamespace ORDER BY 1,2;
SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname='public' ORDER BY tablename,indexname;
SELECT schemaname,tablename,policyname,roles,cmd FROM pg_policies WHERE schemaname='public';
SELECT 'users' AS table_name,count(*) FROM public.users UNION ALL SELECT 'articles',count(*) FROM public.articles UNION ALL SELECT 'personalized_feed',count(*) FROM public.personalized_feed;
SELECT id,title,content_type,processing_allowed,analysis_version FROM public.articles WHERE content_type='demo' ORDER BY id;
