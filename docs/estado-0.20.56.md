# 0.20.56 · Saves e diagnóstico de desempenho

**Meta de engenharia de 60 FPS em 1080p quando possível.** A [0.20.55](estado-0.20.55.md) mediu 60,64 ms por quadro no percurso com 538 funções em 720p. Chegar a 16,67 ms nesse percurso exigiria reduzir o tempo médio em cerca de 72,5%, antes de aumentar a resolução.

## Perfil do jogador

Em caso de falha antes da substituição do arquivo em disco, a criação de pasta, a exclusão, a alteração de atributos e a movimentação restauram os metadados e o indicador de alterações. A cópia reaproveita o mecanismo de recuperação de arquivos editados para preservar também o conteúdo do destino. O formato e as duas gerações do perfil continuam os mesmos.

O [teste ARM64 no PC](../tools/test_profile.py) simula falhas de escrita e de sincronização em sete operações. Nos 14 casos o perfil anterior sobreviveu à gravação de um arquivo independente e à reabertura. A sincronização do diretório após uma renomeação bem-sucedida é um caso distinto, fora desta verificação.

Em 30/12/2026 o [teste no POCO](../tools/poco_save_check.py) passou nas mesmas 14 combinações em armazenamento temporário. Cada caso executou o código de arquivos do port e o armazenamento de perfis do Android com dados sintéticos. Um processo separado releu o conteúdo e os atributos após a falha e uma gravação independente. O teste deixa intacto o diretório privado do aplicativo. Para repetir com o jogo fechado, execute `& $python -B tools/poco_save_check.py --device` depois de configurar o ambiente abaixo.

### Partida existente no POCO em 30/12/2026

| Etapa | Observação |
| --- | --- |
| Atualização sem desinstalar | A 0.20.56 abriu a geração 4.894, igual ao último registro da 0.20.55. |
| Menu e partida | O slot 1 indicou Pântano Tinteiro, 0%, dificuldade Normal e 00:41:38. A cena 299 apresentou uma amostra com imagem no quadro 5.900. |
| Gravação | O perfil registrou 39 gravações consecutivas bem-sucedidas, até a geração 4.933. Elas incluem as gravações da inicialização. |
| Novo processo após a atualização do APK de treino | O perfil abriu na geração 4.933, sem recorrer à geração anterior. |

O [verificador](../tools/poco_save_report.py) compara dois históricos completos do logcat em formato `threadtime`, incluindo as etiquetas `OriNative` e `OriProfile`. Ele rejeita gerações ausentes, falha de escrita ou reabertura em outro ponto. As gravações do perfil incluem configurações do jogo. Para comprovar avanço na campanha, ainda é preciso alcançar um novo ponto de salvamento e retornar a ele depois de reiniciar.

## Compilação e verificação no Windows

Usar o ambiente já preparado do projeto, na raiz do repositório. Executar as compilações em sequência porque compartilham objetos intermediários. Os APKs têm nomes distintos e usam o mesmo pacote e assinatura. Atualizar com o jogo fechado, preservando os dados.

```powershell
$env:ORI_COVERAGE = '1'
$python = '.local/venv/Scripts/python.exe'
& $python -B tools/test_profile.py --stress
& $python -B tools/test_pgo_rest.py
& $python -B -m unittest discover -s tools -p 'test_poco*.py'
& $python -B tools/apk.py --managed --mobile --profiled
& $python -B tools/test_managed.py --check
& $python -B tools/apk.py --managed --mobile --profiled --apa
& $python -B tools/test_managed.py --check --variant apa
& $python -B tools/apk.py --managed --mobile --profiled --pgo-train
& $python -B tools/test_managed.py --check --variant pgo-train
& $python -B tools/test_mobile_wide.py --variant pgo-train
```

O parâmetro histórico `--profiled` seleciona os objetos pré-compilados do GameAssembly. O treinamento do LLVM exige a opção adicional `--pgo-train`. A biblioteca DXVK tem o mesmo hash da variante de 8 MiB da 0.20.55. A transferência intermediária e os blocos compactos só são selecionados no ensaio compatível.

## Android Performance Analyzer

Com a variante `apa` instalada, usar `tools/poco_reuse.py resources-wide` e entrar na cena 299. Capturar com `tools/poco_trace.py ARQUIVO.perfetto PID --serial SERIAL --seconds 25 --apa`. Abrir a captura no [Android Performance Analyzer](https://developer.android.com/android-performance-analyzer) ou no Perfetto. A opção de perfil pelo shell está restrita a essa variante. O aplicativo continua sem depuração completa. A disponibilidade de contadores Vulkan e Mali depende do aparelho.

Os marcadores `Ori/switch/*` indicam o início de uma fatia de lógica, renderização ou outra tarefa. A [consulta SQL](../tools/ori_apa.sql) cruza intervalos completos com a execução real nos núcleos. Verificar perdas de eventos e limitar a análise ao percurso. A seção `frame checks` mede só as verificações do quadro. Nenhum desses marcadores mede diretamente o tempo da GPU.

## LLVM PGO

Com a variante `pgo-train` instalada e o jogo fechado, iniciar `tools/poco_reuse.py resources-wide`. Após a ativação do lote, movimentar o personagem na cena 299. O treinamento grava o perfil completo no quadro elegível 1.200. Conferir `PGO write=0` no log OriNative do processo correto antes de recuperar o arquivo. Os comandos abaixo usam o PID da sessão informado por `poco_reuse.py`.

O primeiro ensaio de 720p iniciou com a bateria a 41,2 °C. A coleta foi interrompida quando o sensor passou de 44,4 para 44,6 °C, antes da ativação do lote. Na segunda compilação, o treino explícito usa brilho de 6% somente na janela do jogo. O hash da biblioteca nativa permaneceu igual. O nome do CSV agora segue a versão numérica do manifesto. No primeiro ensaio o nome ainda indicava 0.20.55, então a identificação foi conferida pelo pacote instalado e pelo PID.

Na segunda tentativa a bateria iniciou a 39,6 °C. A geração 4.933 foi lida novamente e a partida mostrou Ori no Pântano Tinteiro. O perfil chegou à geração 4.972. O lote 2540 ativou no quadro 7.080. A última amostra do jogo foi no quadro 7.190 e o teste parou a 44,6 °C sem gravar o perfil. As duas sessões foram de treinamento em 720p e não fornecem uma medição limpa de FPS.

A terceira compilação de treino também grava amostras parciais aos 60, 360 e 720 quadros elegíveis. Para analisar uma amostra disponível, execute por exemplo `& $python -B tools/ori_pgo.py --poco $gamePid --snapshot 360`. Cada amostra contém os contadores acumulados desde o início. O conversor grava um arquivo de diagnóstico separado por PID e duração, recusa misturar amostras sobrepostas e preserva o perfil de 1.200 quadros usado para recompilar.

Um teste ARM64 isolado no POCO executou a mesma rotina de gravação com uma função sintética. O LLVM leu exatamente 60, 360, 720 e 1.200 chamadas. Os perfis sintéticos foram descartados após a verificação.

```powershell
& $python -B tools/ori_pgo.py --poco $gamePid
& $python -B tools/apk.py --managed --mobile --profiled --pgo-use
& $python -B tools/test_managed.py --check --variant pgo-use
& $python -B tools/test_mobile_wide.py --variant pgo-use
```

O [conversor](../tools/ori_pgo.py) usa o llvm-profdata do mesmo NDK. A compilação com `--pgo-use` aplica o perfil às variantes de funções recompiladas por `mobile_wide.py`. Verificar a seleção das 594 funções, a equivalência dos resultados e as instruções geradas antes de promover o experimento. O treino em 720p não valida o caminho de 1080p.

Use `--poco` com um único Poco autorizado conectado, logo após a gravação, enquanto o processo aparece no logcat. O coletor verifica versão, PID, thread do lote, resultado da gravação e hash do arquivo transferido. O arquivo local `build/managed/ori-056.profile.json` registra os hashes dos perfis e a cobertura por módulo. Uma função com bloco executado conta uma vez, qualquer que seja o custo. A ferramenta de percurso aceita a variante de uso do perfil apenas nos modos `resources-wide` e `resources-wide330`. Ela rejeita as variantes de treino e APA para medições limpas.

## Aquecimento durante a coleta

Nos dois treinos anteriores, a bateria chegou a 44,6 °C antes da gravação final. Na segunda tentativa o jogo avançou apenas 110 quadros depois de ativar a lógica em estudo. Para aproveitar a margem térmica, o treino explícito e a comparação pareada agora aguardam no mínimo 600 quadros na cena 299 e três amostras de imagem distintas, recentes e consecutivas. A última precisa ter sido solicitada após o aquecimento. A troca de cena zera a sequência. O lançamento normal continua exigindo 1.200 quadros antes da ativação.

O treino completo ainda exige 1.200 quadros com o lote ativo. Os arquivos intermediários de 60, 360 e 720 quadros são cumulativos. Não os some entre si nem ao perfil final. A coleta no aparelho deve terminar se a bateria alcançar 44,5 °C ou se o estado térmico do Android chegar a 2.

Na tentativa de 31/12/2026, o aparelho iniciou a 38,5 °C e chegou à tela de título por volta de 41,4 °C. A partida reabriu a geração 4.972 e gravou 39 vezes até a geração 5.011. A cena 299 foi solicitada no quadro 5.444. As nove amostras seguintes ficaram pretas e o contador passou de 6.339 a 6.342 em cerca de 40 segundos. O monitor encerrou o processo ao detectar 44,6 °C. Nenhum lote de treino foi ativado. Os 239 pipelines prontos e zero falhas no quadro 6.000 não explicam por si só o atraso na transição.

Para separar o calor da inicialização do teste de jogo, acrescente `--cool-title` ao comando de treino ou comparação. Essa opção aguarda uma amostra recente com imagem na cena 8, pausa a execução do Unity uma vez e reduz o brilho só na janela do teste. A interface Android segue ativa e consulta a temperatura da bateria a cada quatro segundos. O marcador `PgoRest end` com `battery` entre 1 e 389 confirma o resfriamento solicitado. A espera dura até 12 minutos no treino e na comparação de 720p. A partir do APK `060d79fb`, a comparação em 1080p com blocos de 8 MiB pode esperar até 24 minutos. Um valor negativo indica que a pausa expirou sem a leitura solicitada. O monitor térmico externo permanece necessário durante toda a sessão.

Em 31/12, a primeira pausa expirou com a bateria a 39,5 °C e a sessão terminou no menu. Na seguinte, após expirar a pausa, a continuação foi condicionada a três leituras consecutivas pelo ADB nos últimos 45 segundos, com ambos os indicadores da bateria até 40,2 °C e estado térmico 0. As três leituras foram de 39,8 °C. O primeiro toque não chegou ao jogo com os controles ocultos. O atraso fez a bateria chegar a 41,3 °C na confirmação do slot. O teste terminou a 44,2 °C, com oito amostras pretas na cena 299, sem ativação do lote. O perfil do jogador abriu na geração 5.049 e registrou 39 gravações até 5.088.

### Memória durante a transição

O Android registrou 648.144 páginas entrando na RAM e 717.276 saindo para swap em aproximadamente 38 segundos. Com páginas de 4 KiB, isso representa 2,47 GiB de entrada e 2,74 GiB de saída no sistema inteiro. Esses contadores podem incluir páginas movimentadas várias vezes e memória comprimida. Na parte final da amostra, em cerca de 23 segundos, o jogo registrou 7.896 faltas de página maiores e o sistema 357.479. A pressão de memória coincidiu com a transição, mas ainda é preciso testar sua influência em condições diferentes.

O [coletor de paginação](../tools/poco_paging.py) distingue os contadores do PID dos contadores do Android. Chame `record(shell, pid, caminho)` durante o carregamento e suspenda a amostragem antes das janelas de FPS. Para comparar os extremos de uma coleta, use `& $python -B tools/poco_paging.py AMOSTRAS.jsonl`. A análise rejeita mudança de processo, reinício de contador ou relógio fora de ordem.

### Primeiro treino completo no POCO em 02/01/2027

O APK assinado `359d11c3` iniciou em 1280 × 720 com a bateria a 33,6 °C. O perfil abriu na geração 5.088, sem recuperação, e registrou 39 gravações até 5.127. A bateria estava a 37,9 °C ao sair da pausa no título. A transição entrou na cena 299 e uma captura confirmou o personagem visível. A paginação do sistema continuou alta mesmo nesta execução bem-sucedida. Em 79,9 s de carregamento, as amostras registraram 3.504 MiB de entrada, 3.678 MiB de saída e 106.145 faltas maiores do processo. O intervalo observado é diferente do ensaio de dezembro.

O histórico da abertura contém uma lacuna de 6,794 s anterior à ativação. Após a retomada no mesmo processo, o registro mostra `PlayStart` no quadro 7.080 e os dez `PlayActive` consecutivos até o quadro 8.280, na mesma thread. O LLVM confirmou as três gravações intermediárias e `PGO write=0`. Apenas o arquivo final de 347.224 bytes entrou no perfil. O SHA-256 do arquivo transferido coincidiu com o do aparelho. O perfil convertido tem SHA-256 `b185db3202f6269c410c8167ab109e3fbeaf60ecff2ea24340c4d7e77ccd11d2`.

| Módulo | Com contagem positiva | Compiladas |
| --- | ---: | ---: |
| Unity | 435 | 495 |
| GameAssembly | 99 | 99 |
| Total | 534 | 594 |

O treino ocorreu principalmente em repouso. A verificação visual inicial interrompeu os comandos, e a nova captura após inspeção manual permitiu retomá-los no final da janela. Só o primeiro deslocamento foi confirmado pelo contador de entrada antes da gravação final. A cobertura mostra quais funções executaram, sem indicar a porcentagem do tempo gasto nelas. Não usar este APK instrumentado para estimar o ganho de FPS.

### Recompilação para a comparação de 02/01

O primeiro exame dos objetos interrompeu a compilação ao procurar uma função somente em `.text`. A busca por símbolo mostrou que o LLVM havia colocado a função em `.text.hot`. O verificador agora exige correspondência do nome, tamanho, posição e alinhamento da função com a seção de código, incluindo as seções de uso frequente e raro. O teste do binário vinculado também lê as entradas `ori_control_F_*` na tabela dinâmica.

O controle e a versão PGO recompilaram o mesmo conjunto de 594 funções. O LLVM agrupou 283 em `.text.hot`, 251 em `.text` e 60 em `.text.unlikely`. O código das funções totalizou 1.641.412 bytes no controle e 1.615.048 com PGO, redução de 1,61%. Esse tamanho não mede desempenho. A verificação do APK assinado confirmou 594 entradas, 9.504 caminhos ARM64 e 19.521 instruções de leitura RCpc na variante PGO. A atualização do Poco preservou os dados do aplicativo. O SHA-256 do APK da comparação em 720p é `fbb487384fbdabb9525e12ad8381f683e116593f12ee658996620201f160c3b4`.

Para conferir a presença de código ARM64 para as entradas mapeadas, execute `& $python -B tools/poco_code_inventory.py` no ambiente de compilação. A ferramenta compara a biblioteca local com a cópia dentro do APK pelo SHA-256, lê os símbolos de código e gera `build/managed/coverage-0.20.56-pgo-use.json`. O relatório do APK `fbb48738` encontrou as 219.799 entradas declaradas. Essa verificação não exercita a campanha nem atesta independência da camada de compatibilidade.

## Comparação de FPS com e sem PGO

A compilação `pgo-use` inclui as 594 funções recompiladas e uma cópia das funções da versão de controle, com nomes de entrada distintos. A medição alterna somente o código de lógica do lote 2540. A tarefa de renderização, as cópias 426 e 610, a transferência intermediária e o alocador de 8 MiB ficam iguais nos dois casos. As 538 funções de lógica podem ser chamadas conforme o trecho do jogo.

Use uma sessão independente por resolução. Com o APK de uso instalado, inicie `& $python -B tools/poco_reuse.py resources-wide --paired 720` ou troque o último argumento por `1080`. O modo Full HD exige esse caminho explícito no APK de uso. A opção pelo ícone permanece em 720p. Deixe o personagem parado na cena 299. Colete o histórico desde a abertura, em formato logcat threadtime, com as etiquetas OriNative, OriJobs, OriTextures e OriPerf. Assim que aparecerem PlayStart e ResourcesOn, invoque `& $python -B tools/poco_pgo_bench.py PREFIXO PID ALTURA HISTORICO`.

O [medidor](../tools/poco_pgo_bench.py) confere as dimensões solicitadas e os buffers do SurfaceFlinger. Descarta a primeira janela de aquecimento. Alterna janelas de 120 quadros na ordem controle, PGO, PGO, controle e depois na ordem inversa. A camada de exibição, a cena, o PID, a thread e o contador de entrada precisam permanecer constantes. O cálculo usa os instantes de apresentação e retira quatro buffers em cada extremidade para reduzir a influência da fila de apresentação na troca. O relatório separa as janelas, as médias e os percentis. Comparações com o personagem parado não estimam os FPS em movimento ou durante uma transição.

O contador de entradas é cumulativo desde a abertura. Caso já tenha valor positivo ao entrar na pausa do título, o medidor exige pelo menos três registros estáveis nesse quadro da cena 8. A partir do título são necessários quatro comandos. Se um comando anterior à pausa já tiver aberto o menu principal, confirme a tela e use `--at-menu` para contar os três restantes. Toda a comparação em repouso exige que o contador permaneça constante, inclusive na reanálise local.

### POCO X6 Pro em 02/01/2027 · Ori parado no Pântano Tinteiro

| Resolução e variante | Intervalos | Tempo útil | FPS | Média por quadro | P95 | Pior quadro |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1280 × 720 sem PGO | 447 | 20,51 s | 21,791 | 45,890 ms | 49,913 ms | 107,844 ms |
| 1280 × 720 com PGO | 443 | 20,51 s | 21,596 | 46,304 ms | 49,903 ms | 141,114 ms |

Em 720p a diferença foi de −0,195 FPS (−0,89%). Na primeira rodada o controle marcou 22,580 FPS e o PGO 21,446 FPS (−5,02%). Na segunda, os resultados foram 21,053 e 21,750 FPS (+3,31%). A direção se inverteu e as duas rodadas não demonstram ganho consistente. O limite de 16,67 ms foi ultrapassado em todos os intervalos. Os dois grupos ficaram abaixo das 500 amostras exigidas pelo medidor para o 1% low.

Foram verificados os buffers reais de 1280 × 720, o mesmo processo e a mesma thread em nove marcadores consecutivos, incluindo aquecimento. A bateria informada por `dumpsys battery` variou de 41,9 a 42,7 °C durante a coleta. Dois comandos foram registrados antes da pausa no título. A imagem do menu principal foi reconhecida antes dos três comandos restantes. O contador manteve o valor cinco em todas as amostras da cena 299. A reanálise com `--replay --at-menu` confirmou os resultados. O teste não mede movimento, outros mapas nem travamentos durante o carregamento.

### Preparação do teste em 1080p

O primeiro teste com o APK `fbb48738` iniciou a 39,4 °C. O registro confirmou a solicitação de 1920 × 1080 e blocos de 8 MiB. A pausa começou na cena 8, no quadro 5.290. Após 2.880 intervalos de 250 ms, as três últimas leituras externas ainda indicavam 41,1 °C. O monitor encerrou a sessão antes da partida. Essa tentativa não produziu uma medição de FPS. O perfil abriu na geração 5.204 e registrou 38 gravações até 5.242.

O APK `060d79fbc3543fb84b011508dc87c1cdbfed4c8b15be78e246125bbda741950f` mantém o perfil do LLVM e permite até 5.760 intervalos somente no ensaio pareado em Full HD. O limite de saída antecipada continua em 38,9 °C. Quando a espera expira, o monitor local exige três amostras recentes com os sensores de bateria até 40,2 °C e estado térmico zero para carregar o save. Durante a execução, o monitor interrompe o teste a partir de 44,5 °C ou de estado térmico 2. No PC, passaram 64 casos ARM64 de pausa e as verificações dos 9.504 caminhos do lote.

No POCO, a segunda tentativa começou com o APK `060d79fb` a 40,0 °C. O perfil reabriu na geração 5.242 sem recuperação. O jogo solicitou 1920 × 1080 com blocos de 8 MiB. A pausa no quadro 5.231 durou 5.760 ciclos. As maiores leituras dos sensores de bateria nas três últimas amostras foram 42,3, 42,3 e 42,2 °C. O pico da sessão foi 43,9 °C. Não houve entrada na cena 299 nem comparação de FPS. As duas tentativas começaram em temperaturas diferentes, o que impede atribuir a diferença de temperatura final ao tempo de pausa.

Nesta segunda tentativa o log de gravações pulou da geração 5.261 para 5.266. O último estado observado em execução foi 5.280, sem indicador explícito de falha. A validação da sequência completa falhou e interrompeu a rotina automática de encerramento. O processo foi fechado pelo ADB após conferir que continuava no título, sem mudança no contador de entradas nem gravação recente.

A terceira tentativa abriu a geração 5.280 com `recovered=0`, confirmando a persistência do estado final, e registrou 38 gravações consecutivas até 5.318. A reabertura não recupera os quatro registros faltantes nem comprova avanço da campanha. Durante a espera, pedidos de 30 e 60 Hz não alteraram o modo ativo de 120 Hz. O limite de 120 Hz e a seleção automática de modo foram restaurados.

| Ensaio Full HD | APK | Bateria inicial | Pausa no título | Pico dos sensores | Última leitura para decidir sobre a partida |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | `fbb48738` | 39,4 °C | 12 min | 42,8 °C | 41,1 °C |
| 2 | `060d79fb` | 40,0 °C | 24 min | 43,9 °C | 42,2 °C |
| 3 | `060d79fb` | 37,2 °C | 24 min | 41,2 °C | 41,2 °C |

O estado térmico informado pelo Android permaneceu em zero. O limite preventivo do monitor local impediu o carregamento da partida nos três ensaios. Nenhum chegou ao Pântano Tinteiro ou ativou as janelas de comparação. Os logs confirmam a resolução solicitada, sem verificação dos buffers de gameplay pelo SurfaceFlinger. **Os FPS em 1080p e a diferença com PGO continuam sem medição.** Começar a 37,2 °C e dobrar a pausa não foram suficientes nas condições testadas.

### Recuperação da medição no PC

O campo `by_round` do relatório separa os blocos ABBA e BAAB na ordem em que foram medidos. Cada bloco contém os FPS, os tempos de quadro e a diferença entre as variantes. Para o total e para cada rodada, o medidor divide o número de intervalos pelo tempo útil das respectivas janelas. Isso preserva o peso dos quadros lentos e exclui os intervalos entre janelas.

Com os arquivos locais `windows.log`, `buffers.json`, `pair.jsonl` e o histórico de abertura da mesma execução, repita o comando do medidor com `--replay`. Ele não acessa o celular. A análise completa exige os dois blocos de comparação e gera `pair.json`. Se a coleta parar durante o segundo bloco, use `--replay --first-round` para verificar o primeiro bloco completo, conservando o resultado separado em `pair-first-round.json`. Uma única rodada tem menos amostras. A faixa de temperatura corresponde a toda a coleta disponível. Não há estimativa de FPS para janelas sem cobertura de apresentação.

## Critérios no Poco

1. Verificar o save com um perfil de teste, reabrir e conferir o progresso. Preservar o save pessoal.
2. Medir o controle normal e o candidato sem coleta PGO ou APA, em ordem alternada no mesmo percurso. Registrar temperatura, FPS, 1% low, p95, pausas e a porcentagem dos intervalos acima de 1/60 s em `above_60fps_budget_percent`.
3. Tratar 1080p como ensaio independente. A opção existente `fullhd` solicita 1920 × 1080 no POCO compatível e mantém desativados os experimentos exclusivos de 720p. Confirmar resolução efetiva, entrada e transições antes de comparar FPS. Interromper em caso de aquecimento ou instabilidade.
