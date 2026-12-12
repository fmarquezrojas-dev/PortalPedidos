-- Valores acumulados en el laboratorio, sin textos de consulta ni parámetros.
SELECT
  (SELECT COALESCE(SUM(wait_time_ms),0) FROM sys.dm_os_wait_stats
    WHERE wait_type LIKE 'LCK[_]M[_]%') AS lockWaitMs,
  (SELECT COALESCE(SUM(waiting_tasks_count),0) FROM sys.dm_os_wait_stats
    WHERE wait_type LIKE 'LCK[_]M[_]%') AS lockWaits,
  (SELECT physical_memory_in_use_kb FROM sys.dm_os_process_memory) AS sqlMemoryKiB,
  (SELECT OBJECT_NAME(s.object_id) AS entity, i.name AS idx, user_seeks seeks,
          user_scans scans, user_lookups lookups,user_updates updates
     FROM sys.dm_db_index_usage_stats s JOIN sys.indexes i ON s.object_id=i.object_id AND s.index_id=i.index_id
     WHERE database_id=DB_ID() AND OBJECT_NAME(s.object_id) IN
     ('Customers','Products','InventorySnapshots','SalesOrders','OutboxMessages','AuditEvents','IntegrationAttempts')
     ORDER BY entity,idx FOR JSON PATH) AS indexes,
  (SELECT TOP (30) CONVERT(varchar(20),q.query_hash,1) hash, a.dbid,
      tag.category,
      SUM(q.execution_count) calls,SUM(q.total_elapsed_time) elapsedUs,
      SUM(q.total_logical_reads) logicalReads, SUM(q.total_worker_time) cpuUs
   FROM sys.dm_exec_query_stats q CROSS APPLY sys.dm_exec_sql_text(q.sql_handle) t
   CROSS APPLY (SELECT CONVERT(int,value) dbid FROM sys.dm_exec_plan_attributes(q.plan_handle)
                WHERE attribute='dbid') a
   CROSS APPLY (SELECT CASE WHEN t.text LIKE '%-- Captura: clientes%' THEN 'SearchCustomers'
           WHEN t.text LIKE '%-- Captura: productos%' THEN 'SearchProducts'
           WHEN t.text LIKE '%[[]AspNetUser%' THEN 'Identity'
           WHEN t.text LIKE '%[[]SalesOrders]%' THEN 'SalesOrders'
           WHEN t.text LIKE '%[[]OutboxMessages]%' THEN 'OutboxMessages'
           WHEN t.text LIKE '%[[]Customers]%' THEN 'Customers'
           WHEN t.text LIKE '%[[]Products]%' THEN 'Products'
           WHEN t.text LIKE '%[[]InventorySnapshots]%' THEN 'InventorySnapshots'
           WHEN t.text LIKE '%[[]AuditEvents]%' THEN 'AuditEvents'
           ELSE 'Other' END AS category) tag
   WHERE a.dbid IN (DB_ID(),DB_ID('ErpSimulatorDockerDemo'))
     AND t.text NOT LIKE '%sys.dm_%' AND t.text NOT LIKE '%FOR JSON PATH%'
   GROUP BY q.query_hash,a.dbid,tag.category
   ORDER BY IIF(tag.category IN ('SearchProducts','SearchCustomers'),0,1), SUM(q.total_elapsed_time) DESC FOR JSON PATH) AS queries
FOR JSON PATH, WITHOUT_ARRAY_WRAPPER;
