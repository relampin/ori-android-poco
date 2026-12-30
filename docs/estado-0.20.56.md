# 0.20.56 · Saves e diagnóstico de desempenho

**Meta de engenharia de 60 FPS em 1080p quando possível.** A [0.20.55](estado-0.20.55.md) mediu 60,64 ms por quadro no percurso com 538 funções em 720p. Chegar a 16,67 ms nesse percurso exigiria reduzir o tempo médio em cerca de 72,5%, antes de aumentar a resolução. A 0.20.56 ainda não foi medida no aparelho.

## Perfil do jogador

Em caso de falha antes da substituição do arquivo em disco, a criação de pasta, a exclusão, a alteração de atributos e a movimentação restauram os metadados e o indicador de alterações. A cópia reaproveita o mecanismo de recuperação de arquivos editados para preservar também o conteúdo do destino. O formato e as duas gerações do perfil continuam os mesmos.

O [teste ARM64 no PC](../tools/test_profile.py) simula falhas de escrita e de sincronização em sete operações. Nos 14 casos o perfil anterior sobreviveu à gravação de um arquivo independente e à reabertura. A sincronização do diretório após uma renomeação bem-sucedida é um caso distinto, fora desta verificação.

## Compilação e verificação no Windows

Usar o ambiente já preparado do projeto, na raiz do repositório. Executar as compilações em sequência porque compartilham objetos intermediários. Os APKs têm nomes distintos e usam o mesmo pacote e assinatura. Atualizar com o jogo fechado, preservando os dados.

```powershell
$env:ORI_COVERAGE = '1'
$python = '.local/venv/Scripts/python.exe'
& $python -B tools/test_profile.py --stress
& $python -B -m unittest discover -s tools -p 'test_poco*.py'
& $python -B tools/apk.py --managed --mobile --profiled
& $python -B tools/test_managed.py --check
& $python -B tools/apk.py --managed --mobile --profiled --apa
& $python -B tools/test_managed.py --check --variant apa
& $python -B tools/apk.py --managed --mobile --profiled --pgo-train
& $python -B tools/test_managed.py --check --variant pgo-train
```

O parâmetro histórico `--profiled` seleciona os objetos pré-compilados do GameAssembly. O treinamento do LLVM exige a opção adicional `--pgo-train`. A biblioteca DXVK tem o mesmo hash da variante de 8 MiB da 0.20.55. A transferência intermediária e os blocos compactos só são selecionados no ensaio compatível.

## Android Performance Analyzer

Com a variante `apa` instalada, usar `tools/poco_reuse.py resources-wide` e entrar na cena 299. Capturar com `tools/poco_trace.py ARQUIVO.perfetto PID --serial SERIAL --seconds 25 --apa`. Abrir a captura no [Android Performance Analyzer](https://developer.android.com/android-performance-analyzer) ou no Perfetto. A opção de perfil pelo shell está restrita a essa variante. O aplicativo continua sem depuração completa. A disponibilidade de contadores Vulkan e Mali depende do aparelho.

Os marcadores `Ori/switch/*` indicam o início de uma fatia de lógica, renderização ou outra tarefa. A [consulta SQL](../tools/ori_apa.sql) cruza intervalos completos com a execução real nos núcleos. Verificar perdas de eventos e limitar a análise ao percurso. A seção `frame checks` mede só as verificações do quadro. Nenhum desses marcadores mede diretamente o tempo da GPU.

## LLVM PGO

Com a variante `pgo-train` instalada e o jogo fechado, iniciar `tools/poco_reuse.py resources-wide`. Após a ativação do lote, movimentar o personagem na cena 299. O treinamento grava uma vez, no quadro elegível 1.200. Conferir `PGO write=0` no log OriNative do processo correto antes de recuperar o arquivo. Os comandos abaixo usam o PID da sessão e o serial USB selecionado.

```powershell
$raw = "ori-056-$gamePid.profraw"
& .local/platform-tools/adb.exe -s $serial pull "/sdcard/Android/data/com.poiopro.orinative/files/$raw" "build/managed/$raw"
& $python -B tools/ori_pgo.py "build/managed/$raw"
& $python -B tools/apk.py --managed --mobile --profiled --pgo-use
& $python -B tools/test_managed.py --check --variant pgo-use
```

O [conversor](../tools/ori_pgo.py) usa o llvm-profdata do mesmo NDK. A compilação com `--pgo-use` aplica o perfil às variantes de funções recompiladas por `mobile_wide.py`. Verificar a seleção das 594 funções, a equivalência dos resultados e as instruções geradas antes de promover o experimento. O treino em 720p não valida o caminho de 1080p.

## Critérios no Poco

1. Verificar o save com um perfil de teste, reabrir e conferir o progresso. Preservar o save pessoal.
2. Medir o controle normal e o candidato sem coleta PGO ou APA, em ordem alternada no mesmo percurso. Registrar temperatura, FPS, 1% low, p95, pausas e a porcentagem dos intervalos acima de 1/60 s em `above_60fps_budget_percent`.
3. Tratar 1080p como ensaio independente. A opção existente `fullhd` solicita 1920 × 1080 no POCO compatível e mantém desativados os experimentos exclusivos de 720p. Confirmar resolução efetiva, entrada e transições antes de comparar FPS. Interromper em caso de aquecimento ou instabilidade.
