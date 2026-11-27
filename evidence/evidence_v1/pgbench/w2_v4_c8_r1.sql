\set hot random(1,100)
\if 2 = 2 AND :hot <= 80
  \set n 10
\else
  \set n 1000
\endif
\set src random(1,:n)
\set dst 1 + ((:src - 1 + random(1,:n-1)) % :n)
\set amt random(100,1000)
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT bench11.move(4, gen_random_uuid(), :src, :dst, :amt);
COMMIT;
