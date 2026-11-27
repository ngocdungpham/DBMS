param([string]$Root)
$pg='C:\Program Files\PostgreSQL\17\bin'
$env:PGPASSWORD=(Get-Content "$Root\test-auth.txt" -Raw).Trim()
$env:PGHOST='127.0.0.1'
$env:PGPORT='55481'
$env:PGUSER='nhom11'
$env:PGDATABASE='banking_concurrency'
$env:PGOPTIONS='-c deadlock_timeout=100ms -c statement_timeout=10000'
& "$pg\psql.exe" -w -X -v ON_ERROR_STOP=1 -f "$Root\bench_setup.sql"
if($LASTEXITCODE){exit $LASTEXITCODE}
'workload,v,clients,rep,processed,tps,p95,failed,40P01_final,40001_final,retried,retries,drift,negative,mismatch,commits' | Set-Content "$Root\summary.csv" -Encoding ascii
foreach($rep in 1,2,3){
 foreach($clients in 1,8,16){
  foreach($w in 1,2){
   foreach($k in 0..4){
    $v=1+(($k+$rep-1)%5)
    $id="w${w}_v${v}_c${clients}_r${rep}"
    $isolation=if($v -eq 5){'SERIALIZABLE'}else{'READ COMMITTED'}
    @"
\set hot random(1,100)
\if $w = 2 AND :hot <= 80
  \set n 10
\else
  \set n 1000
\endif
\set src random(1,:n)
\set dst 1 + ((:src - 1 + random(1,:n-1)) % :n)
\set amt random(100,1000)
BEGIN ISOLATION LEVEL $isolation;
SELECT bench11.move($v, gen_random_uuid(), :src, :dst, :amt);
COMMIT;
"@ | Set-Content "$Root\$id.sql" -Encoding ascii
    & "$pg\psql.exe" -w -X -q -v ON_ERROR_STOP=1 -c 'TRUNCATE bench11.transfers,bench11.accounts; INSERT INTO bench11.accounts SELECT i,1000000 FROM generate_series(1,1000) i;'
    if($LASTEXITCODE){exit $LASTEXITCODE}
    $seed=20261126+$rep
    & "$pg\pgbench.exe" -n -M prepared -c $clients -j ([Math]::Min($clients,4)) -t 100 -f "$Root\$id.sql" -l --log-prefix="$Root\$id.pglog" --max-tries=3 --failures-detailed --random-seed=$seed > "$Root\$id.out" 2> "$Root\$id.err"
    if($LASTEXITCODE){Get-Content "$Root\$id.err"; exit $LASTEXITCODE}
    $o=Get-Content "$Root\$id.out" -Raw
    function Metric($pattern){if($o -match $pattern){return $Matches[1]}; return '0'}
    $processed=Metric 'actually processed: (\d+)'
    $tps=Metric '(?m)^tps = ([\d.]+)'
    $failed=Metric 'number of failed transactions: (\d+)'
    $dead=Metric '(?i)number of deadlock failures: (\d+)'
    $serial=Metric '(?i)number of serialization failures: (\d+)'
    $retried=Metric 'number of transactions retried: (\d+)'
    $retries=Metric 'total number of retries: (\d+)'
    $times=@(Get-ChildItem "$Root\$id.pglog*" | Get-Content | ForEach-Object { $fields=$_ -split ' '; if($fields[2] -match '^\d+$'){[int]$fields[2]} } | Sort-Object)
    if($times.Count -ne [int]$processed -or $times.Count -eq 0){throw "Latency log mismatch: $id count $($times.Count) processed $processed"}
    $p95=($times[[int][Math]::Ceiling(.95*$times.Count)-1]/1000.0).ToString('0.000',[cultureinfo]::InvariantCulture)
    $audit=& "$pg\psql.exe" -w -X -At -F ',' -c 'SELECT * FROM bench11.audit;'
    if($LASTEXITCODE -or ($audit -split ',')[-1] -ne "$processed"){throw "Commit audit mismatch: $id $audit $processed"}
    "$w,$v,$clients,$rep,$processed,$tps,$p95,$failed,$dead,$serial,$retried,$retries,$audit" | Add-Content "$Root\summary.csv"
   }
  }
 }
}

