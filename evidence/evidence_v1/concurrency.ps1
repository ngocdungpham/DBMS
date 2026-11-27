param([string]$Root)
$pg='C:\Program Files\PostgreSQL\17\bin\psql.exe'
$env:PGPASSWORD=(Get-Content "$Root\test-auth.txt" -Raw).Trim()
$env:PGHOST='127.0.0.1'
$env:PGPORT='55481'
$env:PGUSER='nhom11'
$env:PGDATABASE='banking_concurrency'
$env:PGOPTIONS='-c deadlock_timeout=100ms -c statement_timeout=10000'
function P([string]$sql){ & $pg -X -w -At -F ',' -v ON_ERROR_STOP=1 -c $sql; if($LASTEXITCODE){throw 'psql failed'} }
P 'CREATE SCHEMA obs11; CREATE TABLE obs11.a(id integer PRIMARY KEY,b integer NOT NULL CHECK(b>=0));'
function Pair($id,$seed,$sql1,$sql2,$audit){
 P $seed
 $file1="$Root\$id-t1.sql"; $file2="$Root\$id-t2.sql"
 ('\set VERBOSITY verbose'+"\n"+$sql1).Replace('\n',"`n") | Set-Content $file1 -Encoding ascii
 ('\set VERBOSITY verbose'+"\n"+$sql2).Replace('\n',"`n") | Set-Content $file2 -Encoding ascii
 $env:PGAPPNAME="nhom11-$id-t1"
 $t1=Start-Process $pg -ArgumentList "-X -w -At -f `"$file1`"" -RedirectStandardOutput "$Root\$id-t1.out" -RedirectStandardError "$Root\$id-t1.err" -PassThru -NoNewWindow
 $found=$false
 for($i=0;$i -lt 25;$i++){
  if((P "SELECT count(*) FROM pg_stat_activity WHERE application_name='nhom11-$id-t1' AND wait_event='PgSleep'") -eq '1'){ $found=$true;break }
  Start-Sleep -Milliseconds 75
 }
 if(!$found){throw "T1 did not reach start marker: $id"}
 $env:PGAPPNAME="nhom11-$id-t2"
 $t2=Start-Process $pg -ArgumentList "-X -w -At -f `"$file2`"" -RedirectStandardOutput "$Root\$id-t2.out" -RedirectStandardError "$Root\$id-t2.err" -PassThru -NoNewWindow
 $t1.WaitForExit()
 $t2.WaitForExit()
 Write-Output "=== $id ==="
 foreach($session in 't1','t2'){
  Write-Output $session
  Get-Content "$Root\$id-$session.out","$Root\$id-$session.err"
 }
 P $audit
}
$fresh='TRUNCATE obs11.a; INSERT INTO obs11.a VALUES(1,150000),(2,0),(3,0);'
$equal='TRUNCATE obs11.a; INSERT INTO obs11.a VALUES(1,150000),(2,150000),(3,0);'
$audit='SELECT id,b FROM obs11.a ORDER BY id; SELECT sum(b),count(*) FILTER(WHERE b<0) FROM obs11.a;'
Pair E03 $fresh 'BEGIN; SELECT b FROM obs11.a WHERE id=1; SELECT pg_sleep(2); UPDATE obs11.a SET b=50000 WHERE id=1; UPDATE obs11.a SET b=b+100000 WHERE id=2; COMMIT;' 'BEGIN; SELECT b FROM obs11.a WHERE id=1; SELECT pg_sleep(3); UPDATE obs11.a SET b=50000 WHERE id=1; UPDATE obs11.a SET b=b+100000 WHERE id=3; COMMIT;' $audit
Pair E04 $equal 'BEGIN; SELECT id FROM obs11.a WHERE id=1 FOR UPDATE; SELECT pg_sleep(2); SELECT id FROM obs11.a WHERE id=2 FOR UPDATE; ROLLBACK;' 'BEGIN; SELECT id FROM obs11.a WHERE id=2 FOR UPDATE; SELECT id FROM obs11.a WHERE id=1 FOR UPDATE; ROLLBACK;' $audit
Pair E07 $fresh 'BEGIN ISOLATION LEVEL SERIALIZABLE; SELECT b FROM obs11.a WHERE id=1; SELECT pg_sleep(2); UPDATE obs11.a SET b=50000 WHERE id=1; UPDATE obs11.a SET b=b+100000 WHERE id=2; COMMIT;' 'BEGIN ISOLATION LEVEL SERIALIZABLE; SELECT b FROM obs11.a WHERE id=1; SELECT pg_sleep(3); UPDATE obs11.a SET b=50000 WHERE id=1; ROLLBACK; BEGIN ISOLATION LEVEL SERIALIZABLE; SELECT b FROM obs11.a WHERE id=1; ROLLBACK;' $audit
Pair E11 $fresh 'BEGIN; UPDATE obs11.a SET b=b-100000 WHERE id=1 AND b>=100000 RETURNING b; SELECT pg_sleep(2); UPDATE obs11.a SET b=b+100000 WHERE id=2; COMMIT;' 'BEGIN; UPDATE obs11.a SET b=b-100000 WHERE id=1 AND b>=100000 RETURNING b; ROLLBACK;' $audit
$reset='TRUNCATE banking_lab.transfers; UPDATE banking_lab.accounts SET balance=initial_balance;'
$check='SELECT account_id,balance FROM banking_lab.accounts ORDER BY account_id; SELECT sum(balance),count(*) FILTER(WHERE balance<0) FROM banking_lab.accounts; SELECT count(*) FROM banking_lab.transfers;'
Pair E05 $reset 'BEGIN; SELECT banking_lab.transfer(''T1'',1,2,700); SELECT pg_sleep(2); COMMIT;' 'BEGIN; SELECT banking_lab.transfer(''T2'',1,3,700); COMMIT;' $check
Pair E06 $reset 'BEGIN; SELECT banking_lab.transfer(''T1'',1,2,100); SELECT pg_sleep(2); COMMIT;' 'BEGIN; SELECT banking_lab.transfer(''T2'',2,1,100); COMMIT;' $check
Pair E08 $reset 'BEGIN; SELECT banking_lab.transfer(''SAME'',1,2,100); SELECT pg_sleep(2); COMMIT;' 'BEGIN; SELECT banking_lab.transfer(''SAME'',1,2,100); COMMIT;' $check
