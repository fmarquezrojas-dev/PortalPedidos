"""Captura local acotada de SQL para correlacionar con las acciones de navigation-test.py."""
import argparse
import json
import subprocess
import time
import uuid
from pathlib import Path


def sql(query, marker=False):
    options = "-d PortalPedidosDockerDemo -H portal-nav-marker" if marker else ""
    result = subprocess.run(["docker", "compose", "exec", "-T", "sql", "bash", "-c",
        'export SQLCMDPASSWORD=$(cat /run/secrets/sql-password); '
        f'exec /opt/mssql-tools18/bin/sqlcmd -C -S localhost -U sa -b -h -1 -W -s "|" {options}'],
        input="SET NOCOUNT ON; SET QUOTED_IDENTIFIER ON;\n" + query, capture_output=True, text=True, encoding="utf-8",
        timeout=30)
    if result.returncode:
        raise RuntimeError(result.stdout.strip() or result.stderr.strip())
    return result.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 1200:
        parser.error("--seconds debe estar entre 1 y 1200")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    db = int(sql("SELECT DB_ID('PortalPedidosDockerDemo')"))
    name = "PortalNav_" + uuid.uuid4().hex
    predicate = f"[sqlserver].[database_id]=({db}) AND [sqlserver].[like_i_sql_unicode_string]([sqlserver].[client_app_name],N'EFCore%')"
    locks = sql("SELECT map_key FROM sys.dm_xe_map_values WHERE name='wait_types' AND map_value LIKE 'LCK_M[_]%'")
    wait = " OR ".join(f"[wait_type]=({int(k)})" for k in locks.splitlines())
    events = [
        f"ADD EVENT sqlserver.rpc_completed(ACTION(package0.event_sequence) WHERE ({predicate}))",
        f"ADD EVENT sqlserver.sql_batch_completed(ACTION(package0.event_sequence) "
        f"WHERE (({predicate}) OR ([sqlserver].[client_hostname]=N'portal-nav-marker')))"]
    events.append(f"ADD EVENT sqlos.wait_info(ACTION(package0.event_sequence) "
                  f"WHERE ([duration]>(0) AND ({wait}) AND {predicate}))")
    last = 0
    with args.output.open("x", encoding="utf-8") as stream:
        sql(f"CREATE EVENT SESSION [{name}] ON SERVER " + ", ".join(events) +
            " ADD TARGET package0.ring_buffer(SET max_memory=2048) WITH (MAX_DISPATCH_LATENCY=1 SECONDS)")
        try:
            sql(f"ALTER EVENT SESSION [{name}] ON SERVER STATE=START")
            end = time.monotonic() + args.seconds
            while time.monotonic() < end:
                time.sleep(min(12, max(0, end - time.monotonic())))
                # El SQL y los parámetros se quedan en el búfer transitorio de SQL Server.
                query = f"""
                DECLARE @buffer xml = (
                    SELECT CONVERT(xml,t.target_data) FROM sys.dm_xe_sessions s
                    JOIN sys.dm_xe_session_targets t ON t.event_session_address=s.address
                    WHERE s.name='{name}'
                );
                WITH events AS (
                    SELECT e.value('(action[@name="event_sequence"]/value)[1]','bigint') seq,
                        e.value('@timestamp','varchar(40)') stamp, e.value('@name','varchar(40)') kind,
                        e.value('(data[@name="duration"]/value)[1]','bigint') duration,
                        e.value('(data[@name="row_count"]/value)[1]','bigint') nrows,
                        e.value('(data[@name="logical_reads"]/value)[1]','bigint') reads,
                        e.value('(data[@name="wait_type"]/text)[1]','varchar(64)') wait,
                        COALESCE(e.value('(data[@name="statement"]/value)[1]','nvarchar(4000)'),
                            e.value('(data[@name="batch_text"]/value)[1]','nvarchar(4000)')) stmt
                    FROM @buffer.nodes('/RingBufferTarget/event') b(e)
                ) SELECT seq,stamp,kind,duration,COALESCE(nrows,0),COALESCE(reads,0),
                    CASE WHEN wait IS NOT NULL THEN wait
                         WHEN stmt LIKE '%/*nav:%' THEN SUBSTRING(stmt, CHARINDEX('/*nav:',stmt)+6,
                            CHARINDEX('*/',stmt,CHARINDEX('/*nav:',stmt))-CHARINDEX('/*nav:',stmt)-6)
                         WHEN stmt LIKE '%sp_reset_connection%' THEN 'reset'
                         WHEN stmt LIKE '%READPAST%' THEN 'outbox-poll'
                         WHEN stmt LIKE '%CatalogSync%' THEN 'catalog'
                         WHEN stmt LIKE '%AspNet%' THEN 'identity-or-business'
                         ELSE 'business' END
                    FROM events WHERE seq>{last} ORDER BY seq"""
                for line in sql(query).splitlines():
                    seq, stamp, kind, duration, rows, reads, category = line.strip().split("|")
                    last = int(seq)
                    record = dict(utc=stamp, kind=kind, duration=int(duration), rows=int(rows),
                                  reads=int(reads), category=category)
                    print(json.dumps(record), file=stream)
                stream.flush()
        finally:
            sql(f"DROP EVENT SESSION [{name}] ON SERVER")
    print(f"Captura SQL completada en {args.output}", flush=True)


if __name__ == "__main__":
    main()
