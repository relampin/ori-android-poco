# Desempenho no POCO X6 Pro · 27/12/2026

## Prioridade atual em 720p

### 0.20.54 e 0.20.55 · Custo da lógica no Pântano Tinteiro

#### Percurso de 16 comandos em 720p

O [APK experimental](https://github.com/relampin/ori-android-poco/commit/04d1f78) manteve os blocos de 8 MiB e a transferência por buffer intermediário. O ensaio usa a cena 299 e o percurso `hill`. A medição é feita pelos tempos de apresentação do SurfaceFlinger, sem o cronômetro por tarefa, o amostrador de funções ou o registro de grandes alocações. As leituras de frequência e temperatura são amostras periódicas.

| Perfil | Intervalos | Duração | FPS | 1% low | Média | Mediana | p95 | p99 | Pausas acima de 200 ms | Maior pausa |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2471 · controle | 961 | 64,610 s | 14,87 | 2,09 | 67,23 ms | 58,11 ms | 116,19 ms | 239,02 ms | 15 | 2.150,07 ms |
| 2540 · 538 funções | 1.066 | 64,643 s | 16,49 | 2,51 | 60,64 ms | 49,88 ms | 97,44 ms | 202,12 ms | 11 | 1.959,13 ms |

**Ganho observado de 1,62 FPS (10,87%).** O tempo médio por quadro caiu 6,59 ms (9,80%). Os intervalos acima de 200 ms somaram 5,87 s no controle e 4,38 s com o lote. A meta de 30 FPS exige 33,33 ms por quadro. Na encosta, a média com o lote ainda excedeu esse orçamento em 27,31 ms. A combinação com a rotina 330 adicional foi medida somente em repouso.

Houve um percurso válido por perfil, primeiro o 2540 e depois o 2471. Ambos começaram a 39,5 °C, usaram o mesmo APK de SHA-256 `41377ef24b3e319405bf0d8b7dea51a02f7bcdc356eae29130f2bd690f385395` e ativaram o perfil no quadro 7.200. As capturas mostram o mesmo ponto de partida e a chegada à mesma encosta. Os contadores de entradas passaram de 4 para 20. As duas sessões mantiveram a cena 299 sem novas leituras de cena ou novos blocos BC7. O percurso de controle foi acompanhado de uma verificação de arquivos no PC. Os tempos de apresentação foram coletados no telefone. A agenda de comandos depende do PC e a ordem dos testes pode ter influenciado o resultado. O par permite estimar a diferença nesta cena. Faltam repetições e outras cenas para avaliar a estabilidade.

**Controle válido.** O processo 16107 completou o trecho entre os quadros 7.621 e 8.583. Em 11 dos 961 intervalos, a duração ficou dentro de 33,33 ms. A maior pausa teve 2.145,03 ms entre quadros prontos e 11,44 ms entre a prontidão e a exibição do último quadro. A bateria marcou de 43,2 a 43,8 °C, estado térmico 0. As frequências medianas das políticas 0, 4 e 7 foram 800, 2.300 e 2.300 MHz. O RSS mediano foi de 2.207 MiB. O executor usou 56,179 s de CPU em 61,935 s (90,71%) e esperou 468 ms na fila. A estimativa foi de 60,98 ms de CPU por intervalo exibido.

**Com as 538 funções.** O processo 27019 ativou o perfil no quadro 7.200. Entre 7.645 e 8.712 foram consumidos 16 comandos. Só 13 dos 1.066 intervalos duraram até 33,33 ms. As 11 pausas acima de 200 ms somaram 4,38 s e terminaram até o segundo 34. Na maior delas, o intervalo entre quadros prontos foi de 1.965,00 ms. Após ficar pronto, o último quadro esperou 5,81 ms pela exibição. As leituras de cena e a contagem de blocos BC7 permaneceram estáveis. A captura posterior ao percurso mostrou Ori na encosta e uma notificação do sistema. Não foi possível determinar se a notificação coincidiu com a coleta.

A bateria estava a 39,5 °C na abertura e entre 43,4 e 43,7 °C no percurso. O estado térmico foi zero. As frequências medianas das políticas 0, 4 e 7 foram de 700, 2.300 e 2.300 MHz. O RSS mediano foi de 2.250 MiB. Em 61,955 s de amostragem do escalonador, o executor utilizou 56,897 s de CPU e esperou 192 ms na fila. A proporção de uso de 91,84% equivale a aproximadamente 55,69 ms de CPU por intervalo exibido, com limites de coleta distintos dos do SurfaceFlinger. Os dados não bastam para 0,1% low. O tempo e a frequência da GPU não foram medidos.

**Controle excluído antes do percurso.** O processo 12833 entrou na mesma cena, mas o contador subiu de quatro para treze antes de ativar o perfil 2471. Uma captura confirmou que a posição inicial de Ori havia mudado. A automação não iniciou os 16 comandos. A opção `--expected-keys 4` de `tools/poco_resources.py` confere o histórico de entradas da cena desde a abertura da partida e volta a conferir o contador antes do primeiro comando. O valor quatro corresponde ao menu utilizado neste par de testes. O verificador aceitou o histórico do processo 27019 e rejeitou o do 12833.

#### Comparação de CPU com os controles em repouso

**Resultado em repouso da [0.20.55 com blocos de 8 MiB](https://github.com/relampin/ori-android-poco/commit/04d1f78).** O Poco completou as seis janelas do diagnóstico em 1280 × 720. As 538 variantes economizaram **3,09 ms de CPU por quadro (8,04%)** na tarefa 0. Acrescentar a rotina 330 economizou mais 2,15 ms, totalizando 5,24 ms (13,64%) frente ao controle. O quadro completo ficou 4,47% e 9,64% mais curto, respectivamente, com os cronômetros ligados.

| Perfil em 720p | Lógica média | Mediana da lógica | CPU da tarefa 11 | Quadro médio | p95 do quadro | Lógica acima de 33,33 ms |
|---|---:|---:|---:|---:|---:|---:|
| 2471 · controle | 38,44 ms | 38,02 ms | 15,12 ms | 54,79 ms | 56,82 ms | 240 de 240 |
| 2540 · 538 funções | 35,35 ms | 34,19 ms | 15,09 ms | 52,34 ms | 64,25 ms | 207 de 240 |
| 2541 · 538 e rotina 330 | 33,20 ms | 32,17 ms | 14,86 ms | 49,51 ms | 54,24 ms | 51 de 240 |

O p95 usa o 228º valor em ordem crescente de 240 quadros. O lote sozinho reduziu a média nas duas passagens, com piora do p95 do quadro nesta amostra. A combinação com a 330 teve o menor tempo médio e o menor p95. Mesmo assim, os 720 quadros completos ultrapassaram 33,33 ms e nenhum passou de 200 ms. Os tempos da tarefa 11 medem CPU na preparação gráfica. A duração na GPU permanece desconhecida. A meta de 30 FPS ainda está aberta.

**Como foi medido.** No processo 29264, o diagnóstico começou no quadro 7.680. Após 120 quadros de aquecimento, foram 37,593 s nos quadros 7.801 a 8.520, sem lacunas. As médias de CPU da tarefa 0 nas seis janelas foram 38,67 → 36,36 → 33,01 → 33,38 → 34,34 → 38,20 ms. A economia das 538 funções, comparada ao controle de cada metade, foi de 5,98% na ida e 10,12% na volta. As duas metades pertencem à mesma sessão. Cinco quadros perderam amostras para identificar funções e mantiveram os tempos medidos. No perfil 2541, a busca da unidade 323 apareceu em 87 de 819 amostras da tarefa 0 em quadros abaixo de 100 ms. A variante experimental que antecipa a rejeição de blocos sem acerto segue fora do APK.

O jogo manteve a cena 299, quatro entradas de menu, 6.626.725 blocos BC7 e 845.272 KiB de leituras de cena. As nove verificações de imagem do diagnóstico tiveram cor e a captura final mostrou Ori no cenário. A bateria começou em 38,9 °C. Durante as janelas medidas, o sensor registrou 43,6 °C, com estado térmico Android 0. As frequências observadas nas políticas 0, 4 e 7 foram de 480 a 2.200 MHz, 1.400 a 2.300 MHz e 2.300 MHz. O PSS mediano foi de 2.535 MiB. O DXVK manteve 1.797,15 MiB reservados e 1.687,54 MiB em uso.

**Entrada na partida.** A textura de transferência de 2.048 × 4.096 foi criada com sucesso. O DXVK tinha 1.932,82 MiB reservados antes do pedido de 32 MiB. O pico de reserva da sessão foi 1.964,82 MiB. Houve duas interrupções do USB antes do menu. O logcat reteve os registros de inicialização e o processo permaneceu o mesmo até o encerramento após a captura. Uma passagem bem-sucedida não demonstra que a falha intermitente no Mali foi eliminada. Como todos os perfis usaram blocos de 8 MiB, a comparação mede o efeito das variantes de lógica com o mesmo alocador.

O [APK 117](https://github.com/relampin/ori-android-poco/commit/287af7f) introduziu duas opções para a tarefa 0 mantendo a transferência por buffer intermediário da 0.20.53. As 538 variantes já estavam disponíveis em testes isolados. O perfil usado nos percursos da 0.20.53 só ativava a 426 e a 610. A pergunta é quanto se ganha ao ligar o lote no mesmo cenário, sem mudar a preparação gráfica. O ícone mantém a configuração anterior.

| Perfil | Lógica da tarefa 0 | Preparação da tarefa 11 |
|---|---|---|
| 2471 · controle | 426 e chamador | 610 |
| 2540 · lote | Controle com 439 variantes do Unity e 99 do GameAssembly | 610 |
| 2541 · lote e 330 | Perfil 2540 com a 330 em RCpc | 610 |

**Primeira aproximação da 0.20.54, evidência parcial.** O controle em 720p completou os 16 comandos na cena 299. O SurfaceFlinger registrou 932 intervalos em 64,635 s, 14,42 FPS e 2,06 FPS de 1% low. A média foi 69,35 ms, a mediana 66,39 ms e o p99 243,86 ms. A amostra foi insuficiente para o 0,1% low. A bateria ficou entre 44,1 e 44,4 °C, estado térmico 0. Frequência mediana das políticas 0, 4 e 7 de 480, 1.900 e 1.900 MHz. RSS mediano de 2.306 MiB. O histórico do Android perdeu a abertura antes do percurso. A resolução, o perfil e a ativação da transferência foram observados em leituras separadas. Essa rodada serve para investigar pausas e fica fora de comparações de ganho.

Os contadores de leituras de cena e blocos BC7 permaneceram estáveis ao longo das 15 pausas acima de 200 ms. No maior intervalo, o tempo entre quadros prontos foi 2.068,01 ms e entre exibições foi 2.058,70 ms. O quadro esperou 10,25 ms da prontidão à exibição. Falta atribuir a demora anterior a tarefas e chamadas. Esses valores não medem o tempo de GPU.

**Protocolo alternado da [0.20.55](https://github.com/relampin/ori-android-poco/commit/60f8c99).** O perfil 2550 usa uma janela inicial de 120 quadros e seis janelas de 120 quadros na ordem 2471, 2540, 2541, 2541, 2540 e 2471. A comparação é feita no mesmo processo, com o personagem parado. A cada janela o executor exige que os dois módulos tenham usado os caminhos previstos. A transição de cena, a perda da cor recente, uma descontinuidade, uma troca de apresentador ou a perda de RCpc cancelam o teste. A coleta de CPU inclui intervalos com menos de oito amostras e sinaliza perdas. O relatório separa os quadros de menos de 100 ms, os de 100 a 200 ms e os acima de 200 ms.

Para repetir com o pacote instalado e o jogo fechado, execute `python tools/start_update_trial.py --mode logic-compare --capture`, abra o mesmo save e mantenha os controles em repouso. O lançador verifica o SHA-256 e guarda registros do processo desde a abertura. Cada leitura precisa coincidir com o fim da anterior em pelo menos quatro linhas. Use `python tools/poco_batch.py HISTÓRICO.log PID` para a análise de CPU. Para medir FPS, reabra em sessões separadas com `--mode resources-base`, `--mode resources-wide` ou `--mode resources-wide330`, sempre com `--capture`. Use `python tools/poco_resources.py PREFIXO PID MODO --route hill --history HISTÓRICO.log`. O diagnóstico com cronômetros fica fora das medições de FPS.

**Verificações locais.** Passaram 214 sequências de ativação em ARM64 emulado e 118 testes das ferramentas de coleta e análise. A biblioteca vinculada passou por 4.752 caminhos de seleção e 594 destinos distintos, incluindo as variantes gráficas. A comparação sintética da 0.20.54 alcançou retornos completos em 213 das 538 funções da lógica. Esses testes não cobrem todos os estados de uma partida.

**Primeira tentativa no aparelho.** A 0.20.55 registrou 1280 × 720, RCpc e a transferência intermediária. O carregamento chegou à cena 296. O teste foi interrompido com a bateria a 44,6 °C e o estado térmico Android em zero, antes da primeira janela da tarefa 0. O histórico anterior ao menu foi preservado. A interrupção foi feita pelo monitor do teste.

**Segunda abertura, blocos de 16 MiB.** A partida chegou à cena 299. No último registro de progresso, quadro 5.829, havia 1.956.372 KiB reservados e 1.860.272 KiB em uso no DXVK. O primeiro quadro elegível para RCpc era o 7.015. A thread Unity ARM64 sofreu SIGSEGV com SEGV_ACCERR antes dessa marca. Nenhum dos três perfis chegou à janela de comparação.

A textura RGBA8 de 2.048 × 4.096 com uso normal foi criada. A de transferência, de 32 MiB, não retornou. A pilha passa por `CreateMappedBuffer`, `DxvkBuffer::allocBuffer` e `tryAllocDeviceMemory`. A biblioteca `libdxandroid.so` do APK tem SHA-256 `310102c10bcfb9b0994afd949dc1f0628eed2827e5609185956bfd95ccc343f2`. No código ARM64, a alocação em `0x28b2ac` já tinha retornado sucesso e o PC de retorno ajustado `0x28b2e8` corresponde à chamada de `vkMapMemory`. A falha ocorreu dentro da Mali, antes de vincular o buffer. Os dois primeiros deslocamentos do driver, `0xa177bc` e `0x1be24c4`, já apareceram em falhas em outras chamadas. A origem interna ainda é desconhecida. A 0.20.54 já tinha alcançado 2.038.804 KiB de pico reservado em uma partida com a mesma resolução, o que impede concluir que exista um limite fixo a partir desta amostra.

**Experimento isolado com blocos de 8 MiB.** A hipótese é reduzir a reserva ociosa durante a transição. Apenas o arquivo objeto da política de memória mudou na lista de 146 unidades do DXVK. Na biblioteca experimental, o tamanho menor só se aplica ao teste de transferência intermediária em 720p com o modo de 16 MiB ativo. O ícone conserva os 16 MiB. O alocador continua pedindo os 32 MiB inteiros para a textura. O APK assinado de referência permanece disponível separadamente.

O [teste da política](tools/test_mobile_pool.py) verificou 32 combinações de opções e cinco tamanhos em ARM64 emulado nas duas bibliotecas. A suíte das ferramentas passou em 120 testes. O instalador verificou assinatura, alinhamento e conteúdo das entradas do APK. Somente `libdxandroid.so` mudou. O Poco confirmou o SHA-256 do APK experimental `41377ef24b3e319405bf0d8b7dea51a02f7bcdc356eae29130f2bd690f385395`.

Para repetir localmente a partir do APK de referência verificado, com o pacote fechado e os arquivos já preparados, use a sequência abaixo. Abra o save ao iniciar a captura e deixe os controles parados. O relatório exige uma única linha de tamanho de bloco compatível com o ensaio. O registro de grandes alocações fica restrito ao diagnóstico.

```powershell
python tools/test_mobile_pool.py --compact-pool
python tools/dx_android.py --trial --probe-present --lanes --stage-updates --compact-pool
python tools/poco_update_trial.py --compact-pool --install
python tools/start_update_trial.py --compact-pool --mode logic-compare --capture
python tools/poco_batch.py HISTORICO.log PID --compact-pool
```

#### Busca da rotina 323 em ARM64

A função `F_160896510` aparecia em 363 das 4.224 amostras da tarefa 0 na 0.20.43. A [variante nova](tools/mobile_scan.py) conserva os 32 primeiros elementos, testa se algum dos elementos do bloco seguinte é igual ao valor buscado e dispensa a combinação de índices quando o bloco inteiro falha. O último bloco e os blocos com acertos usam a lógica original. A variante `ordered_peel` conserva a ordem das oito leituras de 16 bytes por bloco. Ela só é compilada em diretório de teste separado.

O [teste no PC](tools/test_mobile_scan.py) passou a conferir os três vetores constantes no UnityPlayer local. O teste antigo usava o número 32 para indicar ausência, escondendo um acerto na posição 32. O valor conferido foi `0xffffffff`. A versão que mantém o primeiro bloco passou por 4.800 comparações de memória, despacho e registradores, 1.154 casos com acertos múltiplos e 80 comparações da sequência de endereços e tamanhos lidos. Para repetir, execute `python tools/test_mobile_scan.py --wide --skip-misses --ordered --peel`.

**Medições isoladas no Poco.** O [programa de teste](tools/test_scan323.c) usa vetores sintéticos privados e chama diretamente cada corpo da função. O [coletor](tools/poco_scan323.py) confere a ordem de 1.728 medições por execução. Foram 12 blocos de tempo de CPU por combinação, com seis implementações em ordem alternada. As medianas abaixo estão em nanossegundos por chamada, incluindo a preparação dos argumentos. A bateria marcou 43,1 °C nas duas execuções.

| Busca em 1.024 itens | Original 1 | Variante 1 | Original 2 | Variante 2 |
|---|---:|---:|---:|---:|
| Alinhada, sem acerto | 699,83 | 453,44 | 703,88 | 455,03 |
| Alinhada, primeiro item | 44,41 | 44,19 | 44,14 | 44,91 |
| Deslocada 4 bytes, sem acerto | 2.358,59 | 2.229,90 | 2.294,10 | 2.169,17 |
| Deslocada 4 bytes, primeiro item | 91,49 | 91,42 | 91,90 | 91,22 |

A primeira estratégia verificava inclusive o bloco inicial e elevou o custo do acerto imediato para cerca de 48 ns. Manter a primeira iteração recuperou quase todo esse custo. A versão que agrupa leituras foi mais rápida em alguns casos, mas pressupõe um vetor privado. A confirmação de que um endereço é legível não prova essa exclusividade. Os resultados deixam em aberto a distribuição de tamanhos e acertos no jogo, o custo do seletor e a economia por quadro. Nenhuma dessas mudanças entrou na 0.20.55. Para repetir com o jogo fechado, use `python tools/poco_scan323.py --device`.

### Resultados anteriores

**0.20.53 · A variante do DXVK completou dois percursos em 720p no POCO X6 Pro, com média de 17,25 FPS e 40 pausas acima de 200 ms.** A queda durante a subida se repetiu nas versões 0.20.52 e 0.20.53 com o DXVK original. A transferência por buffer intermediário continua experimental. A meta de 30 FPS permanece aberta.

**0.20.51 · A rotina 426 em C++ reduziu o custo isolado, mas o FPS em repouso permaneceu em 21,96.** A partida livre marcou 14,94 FPS com carregamento de texturas. A próxima investigação deve separar os custos de leitura, descompressão e criação de recursos. O percurso mudou e a frequência da CPU foi maior que na 0.20.50.

**A 0.20.50 marcou 17,09 FPS em movimento no POCO X6 Pro em 720p.** A lógica e a renderização já guardam os dados locais de cada tarefa separadamente. O jogo ainda alterna entre elas. A lógica sozinha consumiu 42,69 ms de CPU por quadro no diagnóstico, acima dos 33,33 ms disponíveis para 30 FPS. Com os controles atualizados, houve 15 pausas acima de 200 ms na encosta, ainda na cena 299.

**A 0.20.49 registrou 16,00 FPS em movimento no POCO X6 Pro em 720p.** Com Ori parado, as 65 variantes gráficas elevaram a média de 16,14 para 16,61 FPS. A restrição da thread do DXVK aos núcleos 4 a 6 não trouxe ganho. O percurso teve quatro pausas acima de 200 ms. As mudanças continuam opcionais.

**A 0.20.48 registrou 16,14 FPS em movimento em 720p.** A CPU da tarefa principal caiu de 46,56 para 41,40 ms por quadro no ensaio controlado. Os percursos completos somaram 32 comandos. A meta de 30 FPS continua aberta.

**A 0.20.47 reduziu o custo de CPU da lógica de 47,30 para 44,81 ms por quadro no Pântano Tinteiro.** Com Ori parado, a média limpa passou de 16,54 para 17,23 FPS. Nos dois percursos com a rotina 330 experimental, o Poco registrou 15,94 e 15,39 FPS. Após mais de duas horas com o jogo aberto, a configuração normal marcou 13,61 FPS. A meta de 30 FPS exige 33,33 ms por quadro. A tarefa principal sozinha ainda ultrapassa esse orçamento em 11,48 ms.

### 0.20.53 · Onde o Unity passa o tempo na encosta

[Código do APK 116](https://github.com/relampin/ori-android-poco/commit/72493ccb988fe86189fd30bd4912a58412c9a850). SHA-256 `71b5069a00d633256cdeab0bc1341f887765bb2af647edc39d91b4d41bcd83fa`. O teste usou 1280 × 720, tarefas 426 e 610, perfil 2471, leitor antecipado desligado e BC7 em série. O aplicativo foi atualizado com o perfil existente. A biblioteca DXVK, a correção de geometryStreams e os padrões do ícone foram preservados. Antes do início das medições, o quadro 6063 se repetiu em duas leituras com 4,04 s de intervalo e uma captura mostrou fundo preto. A imagem voltou e o save abriu. As sondas só entraram em ação no quadro 7320.

**Partida sem cronômetros internos.** No controle original sem cronômetros, a aproximação registrou 18,316 FPS em 64,535 s, com 1.182 intervalos, 1% low de 4,561 FPS, média de 54,598 ms e p99 de 165,998 ms. As seis pausas acima de 200 ms chegaram a 390,24 ms. Zero KiB ou blocos BC7 novos. Bateria mediana de 40,2 °C e RSS mediano de 2.272 MiB. Na subida o processo caiu após dois saltos, com 68.285 KiB novos e nenhum bloco BC7 adicional na última amostra. Os 15 primeiros PCs relativos da pilha coincidem com a queda da 0.20.52. Isso mostra que a queda também ocorre com BC7 em série. A captura parcial de 368 intervalos não representa a subida completa.

**Experimento com o DXVK.** A [variante separada](https://github.com/relampin/ori-android-poco/commit/03c42d278a21c93d25147dccec6b83c89a5e3f42) tem SHA-256 `b481b696807aef2c6c0edf271e77290f74f9b0ea7d376dfa7c3d00dc812838aa`. Só mudou `libdxandroid.so` (SHA-256 `310102c10bcfb9b0994afd949dc1f0628eed2827e5609185956bfd95ccc343f2`). No perfil `resources-base` deste pacote, o ramo de atualizações pequenas de `DxvkContext::updateBuffer` passa pelo buffer intermediário já usado nas cópias grandes. A escolha vale desde o início do processo. A confirmação no log é `StagedUpdates enabled=1 limit=4096`. O teste preserva a retenção dos recursos, as barreiras de memória e o comportamento do ícone normal. A primeira tentativa de instalação foi recusada por compressão de `resources.arsc`. O [empacotador](tools/poco_update_trial.py) agora verifica a compressão e o alinhamento, além da assinatura e dos hashes de todos os arquivos.

Para repetir o teste a partir do APK 116 original verificado, use `tools/dx_android.py --trial --probe-present --lanes --stage-updates` e `tools/poco_update_trial.py --install`, seguidos de `tools/start_update_trial.py` com o Poco desbloqueado, conectado por USB e o jogo fechado. O lançador confere o pacote instalado antes de iniciar o perfil `resources-base`. O original continua em `build/Ori-Diagnostico-0.20.53.apk`. Para voltar ao controle com o jogo fechado, use `tools/test_managed.py --install-only`.

**Dois percursos sem cronômetros com o pacote experimental.** Os comandos foram os mesmos em dois processos independentes. Ori apareceu no início, na encosta e ao final. O ponto de carregamento variou. O segundo percurso não reproduziu a mesma pressão de memória do primeiro.

| Rodada e trecho | Segundos | KiB lidos | Blocos BC7 | FPS | 1% low | Média / p99 (ms) | > 200 ms | Máximo (ms) | Bateria °C |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 · aproximação | 64,49 | 0 | 0 | 18,190 | 4,421 | 54,98 / 176,70 | 8 | 315,56 | 39,0 |
| 1 · subida | 60,52 | 84.693 | 1.048.576 | 15,202 | 2,059 | 65,78 / 237,56 | 14 | 1.984,02 | 39,7 |
| 2 · aproximação | 64,53 | 70.826 | 524.288 | 16,797 | 2,004 | 59,53 / 225,51 | 13 | 1.577,25 | 40,5 |
| 2 · subida | 64,49 | 0 | 0 | 18,669 | 4,865 | 53,57 / 157,45 | 5 | 373,54 | 40,8 |

Os 4.381 intervalos somaram 254,031 s, sem incluir as lacunas entre os trechos. A média ponderada pelo tempo foi **17,246 FPS** e o 1% low ficou em 2,798 FPS. A amostra ficou abaixo dos 5.000 intervalos exigidos pelo critério adotado para o 0,1% low. A mediana foi 49,82 ms e o p99 foi 198,92 ms. Só 32 intervalos couberam em 33,33 ms. Em uma simulação aritmética que substitui apenas os 40 intervalos acima de 200 ms por 33,33 ms, a média chegaria a 18,22 FPS. É preciso reduzir também o custo dos quadros comuns.

O Android registrou nível térmico zero. As medianas de frequência das políticas 4 e 7 foram 2,50 GHz. O RSS mediano por trecho foi de 2.294, 2.492, 2.512 e 2.533 MiB, respectivamente. Pelo schedstat, a thread do executor passou 92,98%, 89,19%, 90,88% e 94,35% do tempo em CPU. Essas janelas de coleta são aproximadas. A estimativa de CPU por intervalo apresentado foi 51,1, 58,7, 54,1 e 50,5 ms. Na maior pausa, os quadros ficaram prontos com 1.978,09 ms de diferença e o último levou 12,17 ms até aparecer. Tempo de GPU e frequência da Mali não foram medidos.

**Decisão.** O desvio passou duas vezes pela encosta sem queda. Só uma passagem trouxe os 84.693 KiB durante a subida. A própria versão original também completou uma rodada com instrumentação. A evidência ainda não confirma a causa do SIGSEGV nem ganho de FPS. O desvio continua opcional. O próximo teste deve comparar o preenchimento de blocos com a paleta real antes de qualquer troca no APK. Para o custo contínuo, a prioridade é medir os trechos dominantes da tarefa 0 em quadros comuns. Para o carregamento, é preciso separar a espera da fila do DXVK em Map e Present e contar as tentativas atômicas da tarefa 12.

**Rodada separada com diagnóstico.** O [medidor por quadro](android/managed/stage_meter.h) acompanha o relógio de CPU do executor a cada troca de tarefa cooperativa, o tempo decorrido em operações da ponte Direct3D e as chamadas de espera do escalonador. As categorias se sobrepõem. Por exemplo, a decodificação da textura pode ocorrer entre Map e Unmap e consumir CPU na tarefa de renderização. A duração de uma chamada de cópia mede a submissão no processador. O tempo que a GPU leva para executar a cópia continua desconhecido.

Nos 20 quadros amostrados a cada 120 durante os dois trechos, a mediana do tempo por quadro foi 51,07 ms. A mediana de CPU da tarefa 0 foi 35,93 ms e a da tarefa 11 foi 14,15 ms. A tarefa 0 passou de 33,33 ms em 18 desses 20 quadros. Essa amostra periódica é pequena. O conjunto de quadros selecionados por lentidão ou por criação de textura seria enviesado para estimar o custo habitual.

| Trecho instrumentado | Aproximação | Subida |
|---|---:|---:|
| Duração observada | 68,51 s | 64,54 s |
| Intervalos de apresentação > 200 ms | 5 | 14 |
| Quadros internos > 200 ms | 4 | 15 |
| Soma da duração desses quadros | 890,94 ms | 5.503,40 ms |
| CPU principal / renderização / outras | 271,65 / 58,72 / 1,07 ms | 854,64 / 1.953,93 / 988,96 ms |
| Caminho de leitura | 0 ms | 414,99 ms |
| Criação de texturas | 0 chamadas | 184 em 94,27 ms |
| Map de textura | 0 chamadas | 167 em 400,35 ms |
| Tempo agregado entre Map e Unmap | 0 ms | 1.650,63 ms |
| Unmap / cópia de textura | 0 / 0 ms | 0,31 / 0,26 ms |
| Present | 436,21 ms | 297,42 ms |

Os intervalos exibidos pelo SurfaceFlinger e os intervalos internos do executor usam limites diferentes. Na aproximação, três das quatro pausas internas passaram de 130 ms em Present sem leituras novas. Na subida, as duas janelas de progresso com leituras somaram 84.693 KiB, 1.048.576 blocos BC7 e dez das 14 pausas de apresentação. As outras quatro ocorreram sem novos blocos ou leituras. O nível térmico permaneceu em zero. Os tempos medidos por chamadas não separam escalonamento do Android, fila de comandos e espera de GPU.

| Quadro interno | Duração | O que foi medido |
|---|---:|---|
| 9.841 | 1.655,07 ms | 2.182 leituras em 304,48 ms. As tarefas além da 0 e da 11 consumiram 896,07 ms de CPU. A tarefa 12 recebeu 90 de 100 amostras. Nenhuma textura criada ou mapeada. |
| 9.851 | 377,47 ms | 23 Map somaram 130,80 ms. Uma única chamada ocupou 119,61 ms. |
| 9.862 | 212,37 ms | O maior Map individual levou 123,94 ms na tarefa 11. |
| 9.868 | 532,02 ms | 406,24 ms entre Map e Unmap. A tarefa 11 consumiu 446,65 ms de CPU. A decodificação BC7 em série no mesmo intervalo levou 236,22 ms. |

**Sincronização.** Nos 19 quadros internos acima de 200 ms, o escalonador registrou 64 trocas por espera de objeto, 19 por temporizador e uma de outro tipo. Nenhuma troca por mutex, seção crítica ou variável de condição e nenhum sono via `host_delay`. As trocas podem ceder a vez a outra tarefa executável. Esses contadores não descartam bloqueios em chamadas nativas nem tentativas atômicas repetidas. Na tarefa 12, 19 amostras do quadro 9.841 coincidiram em `F_160883250+0x84`, uma leitura com semântica de aquisição antes de uma operação atômica de 128 bits. O número de tentativas falhas é desconhecido. Não há fundamento para remover as barreiras.

**Preenchimento.** Das 372 amostras válidas de CPU nas pausas internas da subida, 196 eram da tarefa 11. A rotina `F_160749060` respondeu por 84 delas e `ori_prep_copy` por 45. A primeira opera em blocos de 16 bytes com índices de cor de dois bits e de alfa de três bits, compatíveis com BC3/DXT5. As amostras apontam para o preenchimento dos pixels. A sondagem é por tempo de CPU a cada 9,7 ms, com envio de grupos a partir de oito amostras. O grupo do quadro 9.858 foi descartado após perda de uma amostra.

**Teste isolado no Poco.** O [protótipo de preenchimento BC3](tools/test_bc3_fill.c) recebe uma paleta sintética também usada na referência. A referência é compilada no PC a partir da tradução local verificada. O [teste](tools/test_bc3_fill.py) conferiu 16 casos de alinhamento e passo em ARM64 emulado e no aparelho, os 65.536 pares de extremos de alfa com os oito índices e uma textura artificial de 2048 × 2048 no Poco. Os pixels comparados foram iguais. Com a bateria a 40,7 °C, seis repetições de cada caminho em ordem ABBA deram estas medianas.

| Preenchimento de 262.144 blocos | Tempo decorrido | Tempo de CPU |
|---|---:|---:|
| Referência traduzida com paleta artificial | 140,04 ms | 139,46 ms |
| Protótipo ARM64 com a mesma paleta | 7,51 ms | 7,41 ms |

O teste mede a expansão de blocos com buffers privados. Faltam validar a função de paleta usada pelo jogo, registradores, memória compartilhada, formatos e limites das texturas. O protótipo permanece fora do APK. Não se pode converter esse resultado em ganho de FPS.

**Como reproduzir.** Use `tools/poco_reuse.py resources-base-timing` no aparelho com o APK 116. A partir do mesmo save, siga os dois percursos da 0.20.52 com o perfil correspondente. O coletor mantém os segmentos sobrepostos do log durante os percursos instrumentados. Rode `tools/poco_stages.py HISTÓRICO.log PERCURSO.json` com o histórico completo desde o lançamento, o recibo da instalação e os símbolos locais. Para o ensaio de FPS, reinicie em `resources-base`. O [analisador](tools/poco_stages.py) rejeita mudanças de PID, divergência de relógios, pacotes incompletos ou ausência de confirmação da tarefa.

### 0.20.52 · Leitura antecipada de cenas e BC7 paralelo

[Código do APK 115](https://github.com/relampin/ori-android-poco/commit/6964594d8f4ba755d71d5587ce531d18794cd593). SHA-256 `ae0c6fcbcd3ce2a90d3f68d4f89b4d1edc3213725b3f44323e44c82c0b595b8c`. Atualização no POCO X6 Pro com o perfil existente. A biblioteca DXVK tem o mesmo hash da 0.20.51. A versão anterior está preservada localmente no ponto de recuperação `786c8c0`.

**O que mudou.** O [leitor assíncrono](android/managed/scene_cache.h) copia trechos dos arquivos de cena já mapeados para três blocos privados de 512 KiB. A partir de uma leitura de pelo menos 16 KiB, tenta antecipar o próximo trecho contíguo. O proprietário do cursor usa somente blocos prontos. Se o bloco estiver incompleto, ausente ou ocupado, o caminho normal atende os bytes restantes. O leitor respeita o fim de cada subarquivo e termina antes da liberação dos mapeamentos. Saves, arquivos graváveis e objetos gráficos ficam fora da fila.

O [modo de teste](android/managed/resource_trial.h) integra o grupo de threads existente à partida com as rotinas 426 e 610. A partir de 262.144 blocos BC7, até oito participantes, incluindo a thread chamadora, decodificam faixas independentes de quatro linhas de blocos por vez. A chamada aguarda a conclusão de todas as faixas antes de devolver a textura ao Unity. Isso ainda pode bloquear o quadro. O teste é restrito à cena 299 após a confirmação de imagem, RCpc e perfil 2471. O ícone normal continua com a configuração anterior.

**Validação fora do jogo no Poco.** O [teste com dados artificiais](tools/test_resources.c) verificou 2.700 leituras, uma página protegida ao final do arquivo, contenção, 30 reinícios e igualdade de pixels nas oito variantes. No teste isolado de BC7, as medianas de quatro execuções por configuração, com a bateria a 41,4 °C, foram as seguintes.

| Textura | Série | 4 participantes | 8 participantes |
|---|---:|---:|---:|
| 2048 × 2048 | 50,57 ms | 15,20 ms | 13,67 ms |
| 4096 × 4096 | 202,30 ms | 53,73 ms | 47,57 ms |

**Partida em 1280 × 720.** O percurso parte do primeiro slot no Pântano Tinteiro. A aproximação combina doze deslocamentos para a direita e quatro saltos separados. Na subida, oito pares de direita e salto simultâneos ajudam a vencer o obstáculo. Cada medição usa os horários de apresentação do SurfaceFlinger, 16 comandos confirmados e o mesmo processo do início ao fim do trecho. Os contadores de tempo internos ficam desligados. A contagem de leituras vem do CSV do jogo, com amostras a cada quatro segundos aproximadamente.

| Perfil e trecho | KiB lidos | Blocos BC7 | FPS | 1% low | Média / p99 (ms) | > 200 ms | Máximo (ms) | Bateria °C |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Controle · aproximação | 70.826 | 524.288 | 17,284 | 2,204 | 57,86 / 175,69 | 10 | 1.436,04 | 41,8 |
| Controle · subida | 0 | 0 | 18,100 | 2,417 | 55,25 / 165,98 | 8 | 1.693,48 | 42,5 |
| Leitor + BC7 · aproximação | 0 | 0 | 18,139 | 4,342 | 55,13 / 176,82 | 7 | 307,20 | 42,2 |
| Leitor + BC7 · subida | 84.693 | 1.048.576 | 15,654 | 1,975 | 63,88 / 255,77 | 14 | 2.108,52 | 43,1 |
| BC7 · aproximação 1 | 0 | 0 | 19,082 | 4,879 | 52,41 / 149,43 | 6 | 332,01 | 42,3 |
| BC7 · aproximação 2 | 0 | 0 | 18,901 | 4,909 | 52,91 / 149,39 | 6 | 282,04 | 40,3 |

Os trechos duraram de 64,49 a 68,56 s. Os recursos carregaram em pontos diferentes. As duas aproximações com BC7 isolado não acionaram o decodificador. A primeira sessão foi interrompida após a aproximação. Outra tentativa terminou no menu durante uma limpeza de aplicativos do sistema. Na repetição, a subida terminou em SIGSEGV após dois saltos. Excluí as subidas incompletas da tabela.

**Falha gráfica.** A última amostra da subida indicava mais 68.285 KiB e nenhum bloco BC7 adicional. As últimas chamadas de criação de textura registraram sucesso. A thread de comandos do DXVK caiu no driver Mali, com `DxvkContext::updateBuffer` no PC relativo `0x2be08c` de `libdxandroid.so` (SHA-256 `ff6745a7231248d7d7152a3e4d732025503b52eff6b61b7100f4ce72f23c3b33`). A instrução ARM64 chama `vkCmdUpdateBuffer` no ramo de até 4 KiB. A pilha identifica a chamada. A origem do acesso inválido continua em aberto. A evidência não basta para atribuir a falha ao decodificador ou à alocação do buffer.

Na subida com ambas as opções, doze pausas terminaram nas duas janelas com leitura. A primeira trouxe 49.828 KiB e nenhum bloco BC7 concluído. A segunda trouxe 34.865 KiB e 1.048.576 blocos. O pior intervalo levou 2.108,52 ms. Entre quadros prontos passaram 2.110,70 ms e o último levou 9,20 ms para aparecer após ficar pronto. Esses dados não medem tempo de GPU. Em 99,5% dos intervalos da subida o tempo ultrapassou 33,33 ms. A amostra é insuficiente para o 0,1% low pelo critério de cinco intervalos. O nível térmico informado pelo Android permaneceu em zero.

**Diagnóstico separado, sem usar os FPS para comparar.** Na repetição com cronômetros, o carregamento ocorreu durante a aproximação. Foram 70.826 KiB e 524.288 blocos BC7. Oito participantes decodificaram a textura de 2048 × 4096 em 61,491 ms. O leitor enfileirou 32.716.020 bytes. Quatro leituras reaproveitaram 660.480 dos 61.634.648 bytes elegíveis (1,07%). A taxa é baixa para justificar a cópia especulativa como padrão.

| Quadro | Duração | Tempo no caminho de leitura | Present | Evidência |
|---|---:|---:|---:|---|
| 8.835 | 1.624,101 ms | 284,958 ms | 0,396 ms | 1.629 leituras |
| 8.836 | 1.226,165 ms | 15,010 ms | 0,170 ms | 26 leituras |
| 8.844 | 653,335 ms | 0 ms | 0,109 ms | Criação de dois pares de texturas 2048 × 2048 no intervalo |
| 8.846 | 225,022 ms | 0 ms | 0,099 ms | Decodificação BC7 de 61,491 ms no intervalo |

As medições de leitura incluem a cópia dos bytes no executor. A fila tem sua própria thread. O log `FrameIO` é seletivo e não permite somar o tempo total de leitura da partida. A duração das chamadas de criação, preenchimento e transferência de texturas ainda precisa ser medida separadamente. Também houve cinco pausas acima de 200 ms na subida de diagnóstico sem leituras adicionais ou novos blocos BC7.

**Reprodução.** Com o APK instalado, inicie `tools/poco_reuse.py resources-base`, `resources-read`, `resources-bc7` ou `resources-both` no ambiente Python do projeto. O sufixo `-timing` liga os cronômetros apenas no diagnóstico. Preserve desde a abertura os registros de OriNative, OriJobs, OriPerf e OriTextures com PID e formato threadtime. Depois de carregar a partida, use `tools/poco_resources.py PREFIXO PID MODO --route hill` e depois `--route climb` na base da encosta. Se o Android descartar o início do log, use `--history` com capturas em ordem e sobreposição exata ou `--launch-log` para uma retomada validada. O relatório de janelas aceita `--unit 2471`.

### 0.20.51 · Extração de três valores em C++ para ARM64

[Código do APK 114](https://github.com/relampin/ori-android-poco/commit/44bb6b15085cf8216ded98de2e67e15bd82efe19). SHA-256 `d465c5abab02b6cc585c08c179d60fdefd9faba9ce242444d617c6d4835c102c`. Instalação por atualização no Poco. O certificado de assinatura e o hash da biblioteca DXVK coincidem com a 0.20.50. A versão anterior foi preservada e conferida antes do teste.

**Escolha da rotina.** A função `F_160b0b6b0` apareceu em 262 amostras da tarefa 0 no perfil da 0.20.43. Esse dado histórico orientou a escolha. Os quatro pontos de chamada dentro de `F_160b0fb50` sempre passam três elementos. Para copiar 12 bytes, o código traduzido materializava 16 registradores inteiros e 16 XMM no estado da CPU e recarregava parte deles na volta. O [gerador](tools/mobile_pair.py) verifica a impressão digital do chamador e os quatro locais antes de especializá-los.

O [trecho em C++](android/managed/gather3.hpp) lê uma coluna de três registros de 16 bytes diretamente dentro do chamador. Mantém a extensão de sinal do índice, a ordem das leituras e escritas, as barreiras para acessos desalinhados, o cursor, os bytes da pilha e os resultados vivos. A opção preserva o caminho RCpc anterior. O restante da função usa o código traduzido. A camada Win64 e o DXVK continuam necessários.

**Conferência no PC.** As 1.296 comparações do chamador cobriram os quatro pontos de chamada e mais 40 compararam sobreposição e cursores desalinhados. Os 10.192 bytes do novo chamador e os 556 da rotina anterior conferem com a biblioteca do APK. Passaram 185 cenários do seletor e 4.752 verificações de roteamento das 594 variantes anteriores.

**Teste sintético no Poco.** O [programa isolado](tools/test_native426.c) usa dados fictícios. A primeira execução recebeu SIGSEGV no caminho de referência porque os argumentos na pilha eram reutilizados depois de modificados. O teste agora restaura os argumentos antes de cada chamada. A comparação de memória passou em quatro casos. Medianas de CPU da thread, em nanossegundos por chamada do conjunto inteiro, com 12 blocos de 10.000 chamadas por opção e alternância A/B/B/A. Bateria a 33,7 °C no início e no fim.

| Caminho e alinhamento | RCpc anterior | C++ | Redução |
|---|---:|---:|---:|
| 0, alinhado | 586,9 | 261,1 | 55,5% |
| 0, desalinhado | 1.437,0 | 1.201,2 | 16,4% |
| 1, alinhado | 615,7 | 304,8 | 50,5% |
| 1, desalinhado | 1.866,7 | 1.584,9 | 15,1% |

Esses percentuais se referem ao teste isolado. Para repetir a medição com o jogo fechado, compile a versão móvel e execute `python tools/poco_native426.py`. No PC, use `python tools/test_mobile_pair.py --linked` e `python tools/test_logic_gate.py`. Para medir os FPS, use `python tools/poco_split_run.py logicnativeplay` em 720p. Para os tempos de CPU das tarefas, use `logicnativecost` em outra sessão. O perfil 2510 mantém as variantes anteriores da lógica e da renderização em ambos os grupos. Só muda a implementação da 426 na tarefa 0. O seletor exige a cena 299, suporte a RCpc, aquecimento e imagem recente com cor. O ícone mantém a configuração anterior.

**Primeira abertura com leitura antecipada.** O jogo exibiu o menu e o save Normal a 0%. A entrada na partida terminou em SIGSEGV no módulo Mali, durante a criação de uma textura de transferência de 2.048 × 4.096 em formato 28. O último registro de progresso, no quadro 6.615, indicava nível solicitado 301, 2.005.524 KiB reservados e 1.933.545 KiB em uso pelo DXVK. A pilha passou por `CreateMappedBuffer`, `allocBuffer` e `tryAllocDeviceMemory`. O endereço `0x28b22c` da biblioteca verificada corresponde à chamada de `vkAllocateMemory`, antes de `vkMapMemory` e da vinculação do buffer. Os dois primeiros deslocamentos do Mali coincidem com os observados em versões anteriores. O motivo interno da falha permanece aberto. O registro indica saída do aquecimento no quadro 6.615, antes do mínimo de 7.800. A rotina experimental ainda estava desligada. Essa tentativa ficou fora da medição.

**Segunda abertura, sem leitura antecipada.** O PID 29416 manteve o perfil e completou o carregamento do Pântano Tinteiro. Houve uma pausa de 11,772 s entre apresentações durante a entrada. O personagem apareceu antes da comparação. Uma abertura bem-sucedida não isola a causa do SIGSEGV anterior.

**Ensaio em repouso.** No intervalo do quadro 8.160 ao 9.600, os três primeiros e os três últimos blocos de 120 quadros usaram a 426 anterior. Os seis centrais confirmaram a ativação do C++. Todas as janelas mantiveram 330, 610 e as variantes ampliadas de lógica e renderização. A contagem de entradas permaneceu em sete. Os intervalos de exibição usam apenas os limites internos verificados pelo SurfaceFlinger. O relógio de CPU mede a thread do executor inteiro. Os temporizadores por tarefa e o Perfetto estavam desligados.

| Medição em 1280 × 720 | Referência combinada | C++ na 426 |
|---|---:|---:|
| Intervalos exibidos | 529 | 619 |
| FPS | 21,959 | 21,957 |
| 1% low (FPS) | 13,381 | 15,327 |
| Média (ms) | 45,540 | 45,544 |
| P95 (ms) | 49,894 | 49,965 |
| P99 (ms) | 66,406 | 58,155 |
| CPU do executor (ms por quadro) | 41,892 | 41,766 |

As médias dos controles foram 22,000 e 21,917 FPS. A variação dos controles excede a diferença de média entre as implementações. Só três janelas tiveram amostras suficientes com uma única frequência da política 7. A 2,5 GHz, a CPU do executor levou 41,635 ms na janela de referência e 41,654 ms nas duas experimentais. A melhora aparente no 1% low ainda precisa de repetição. A média não demonstrou benefício. Mantivemos o experimento fora do ícone.

**Movimento.** A primeira tentativa parou com entradas adicionais. Na segunda, o contador chegou a 16 comandos, mas o histórico do Android perdeu o evento inicial e a captura de apresentação só confirmou 15. O [coletor](tools/poco_route.py) agora permite iniciar uma nova rota após verificar o relatório anterior e a sequência de ativações do mesmo processo. A terceira tentativa recebeu comandos adicionais e foi encerrada. Nenhuma média desses percursos entrou na comparação.

**Partida livre, sem envio de comandos pelo PC.** Entre os quadros 17.301 e 18.206, foram 36 entradas, incluindo trechos de repouso, com confirmação contínua da rotina nativa na cena 299. O [analisador](tools/poco_stream_report.py) cruzou o progresso do aplicativo com as 904 apresentações consecutivas em 60,509 s. Foram 14,940 FPS, 1% low de 1,934 FPS, média de 66,935 ms, P95 de 141,114 ms, P99 de 273,673 ms e 21 pausas acima de 200 ms. A amostra é insuficiente para 0,1% low. O máximo foi de 1.618,754 ms, com intervalo de 1.610,840 ms entre quadros prontos. RSS máximo de 2.649.900 KiB, bateria de 42,9 a 43,2 °C, estado térmico 0 e política 7 com mediana de 2,3 GHz. Não houve medição direta de tempo de GPU ou comparação controlada em movimento.

| Faixa entre amostras | Aumento do contador de leitura (KiB) | Novos blocos BC7 | Pausas acima de 200 ms |
|---|---:|---:|---:|
| 17.301 a 17.761 | 0 | 0 | 4 |
| 17.761 a 17.777 | 49.828 | 0 | 6 |
| 17.777 a 17.808 | 34.865 | 1.048.576 | 6 |
| 17.808 a 18.206 | 0 | 0 | 5 |

Cada pausa entra na faixa em que termina. A maior começou aos 23,78 s e terminou aos 25,40 s, cruzando a amostra de 24,22 s. A primeira faixa com leituras terminou antes do avanço do contador de BC7. Houve criação de texturas e de buffers de transferência, inclusive de 4.096 × 4.096. O contador de nível solicitado permaneceu em 299. As amostras de aproximadamente quatro segundos não permitem separar o custo de cada operação nem atribuir a pausa de 1,62 s apenas ao decodificador.

**Próxima medição.** Registrar os intervalos de leitura, decodificação e envio de texturas por quadro na mesma passagem, além das faltas de página. Comparar depois o decodificador em série com o escalonador de texturas já existente, mantendo as demais opções fixas. Medir a partida limpa separadamente. O ganho do teste isolado da 426 não justifica ativar outras reescritas em conjunto.

### 0.20.50 · Estado de execução e pausas de carregamento

[Código da primeira compilação do APK 113](https://github.com/relampin/ori-android-poco/commit/70fb1b4f8c81e127df8a316527c0a6af25723fbd). SHA-256 `4cb21664197af46d0d4f847432f016f946dfd11ef417ea88ac2d7abd97e69156`. O certificado e a biblioteca DXVK coincidem com a 0.20.49. A instalação por atualização preservou os dados. A cópia local da versão 112 foi verificada antes da alteração.

**Separação do estado.** O port já mantinha registradores, pilhas, TEB e TLS estático próprios por tarefa. As APIs Win64 usavam uma área comum de TLS dinâmico, último erro e identificador. Agora cada tarefa tem um [registro próprio](android/guest_local.h). Cada thread nativa seleciona seu registro e a troca de tarefa dispensa duas cópias de 1.024 bytes. Antes de reutilizar uma posição, o executor limpa os dados da tarefa anterior. O monitor lê o identificador publicado pelo executor.

O [teste de concorrência](tools/test_guest_local.c) executou em duas threads ARM64 no Poco com os pontos de entrada Win64 reais do port e dados sintéticos. As 131.072 verificações de TLS passaram, incluindo as verificações adicionais de identidade, último erro e reciclagem. Os ensaios com desenho simulado passaram por 240 chamadas individuais e 720 lotes. No PC, a biblioteca ligada passou por 4.752 caminhos de seleção e 171 cenários do controlador. Houve 509 funções com estados comparáveis e 241 com pelo menos um retorno sintético, sem divergências nas fronteiras comparáveis. O teste offline sem Bionic recompila as APIs de compatibilidade sem os ganchos nativos de diagnóstico.

As duas pilhas do Unity continuam se alternando no jogo. A alocação de índices TLS, a fila de eventos, as seções críticas, o heap e a tabela de objetos gráficos ainda dependem de um único executor. Liberar as duas pilhas ao mesmo tempo exigiria tornar seguras essas operações e verificar a ordem de acesso aos mesmos buffers. A CPU da tarefa 0, isoladamente, já excedia o orçamento de 33,33 ms na 0.20.49.

**Leitura antecipada.** O parâmetro `--stream-hints` cria uma thread com uma fila de oito pedidos. Ela solicita ao Android até 512 KiB por vez com `MADV_WILLNEED` depois de leituras de cenário. Usa apenas páginas inteiras dentro do trecho lógico do arquivo, inclusive nos pacotes de cenas. Não recebe ponteiros para o destino Win64 nem objetos D3D. O encerramento espera a auxiliar antes de desfazer os mapeamentos. O teste sintético no Poco validou limites de 4 e 16 KiB, integridade da memória somente leitura e 30 ciclos de inicialização e encerramento. A aceitação de um pedido pelo Android não garante que os dados estejam na RAM na hora de usar.

**Pausas.** O diagnóstico `FrameIO` registra mudanças de nível solicitado, quadros a partir de 100 ms e leituras de ao menos 1 MiB por quadro. Ele mede o tempo de cópia dentro de ReadFile para arquivos de cena e o tempo na chamada de apresentação. Uma falta de página pode ocorrer em outros endereços. Os registros são esparsos e não medem todo o tráfego de disco. O [analisador](tools/poco_transition.py) cruza esses registros com faltas de página e CPU da thread. Os intervalos de exibição são aceitos apenas quando os dois carimbos consecutivos aparecem juntos no histórico da mesma superfície.

**Primeira compilação sem os contadores de tarefas e sem Perfetto.** O perfil `logicrenderplay --stream-hints` mantém 426, 610, o perfil experimental de lógica e o estado separado nos dois grupos. O controlador alterna apenas as 65 variantes da tarefa 11, em blocos de 360, 720 e 360 quadros. Os intervalos de exibição usam os limites internos confirmados pelo SurfaceFlinger. Depois da comparação, as variantes ficam ligadas durante o percurso.

| Cena 299 em 1280 × 720 | Referência parada | Variantes paradas | Percurso de 16 comandos |
|---|---:|---:|---:|
| FPS exibidos | 16,899 | 17,390 | 17,057 |
| CPU do executor por quadro (ms) | 58,200 | 56,620 | — |
| Tempo de parede do executor por quadro (ms) | 59,254 | 57,498 | — |

Os controles registraram 16,811 e 16,969 FPS. A diferença de 2,91% é entre os grupos dessa sessão. A comparação histórica com os 15,999 FPS em movimento da 0.20.49 mistura versões, temperaturas e frequências. A política de CPU 7 ficou em 1,9 GHz nesta rodada e em 1,8 GHz na anterior. Não há estimativa isolada do ganho da remoção de cópias de TLS.

O percurso fixo cobriu 1.173 intervalos em 68,769 s. A média foi de 58,626 ms, com P95 de 66,440 ms, P99 de 85,373 ms e 1% low de 6,338 FPS. Amostra insuficiente para 0,1% low. A bateria variou de 40,4 a 40,5 °C, com estado térmico 0. O RSS máximo foi de 2.329.404 KiB. A thread do executor ocupou 97,77% do período amostrado. Apenas dois intervalos couberam em 33,33 ms. A exclusão hipotética das duas pausas de 232,534 e 406,784 ms elevaria a média a 17,188 FPS. Reduzir as pausas e reduzir o custo recorrente são dois objetivos distintos.

**Deslocamento adicional.** O [teste de área](tools/poco_area.py) enviou oito comandos para a direita após o percurso fixo. Houve 18 intervalos acima de 200 ms em 509 intervalos observados. O pior foi de 481,633 ms, com 469,835 ms entre sinalizações de quadro pronto e 23,734 ms entre a segunda sinalização e a exibição. A cena indicada continuou em 299 e o contador de blocos permaneceu em 6.626.725. Esse trecho variável fica fora da média de FPS.

**Entrada no jogo.** Com antecipação, o Android aceitou 1.782 solicitações até o quadro 5.640. Houve um intervalo de 15,490 s entre apresentações, contra 15,142 s no ensaio anterior da 0.20.49. O tempo entre sinalizações de quadro pronto foi de 15,465 s. A antecipação continua opcional porque não demonstrou reduzir a pausa.

**Comparação instrumentada na cena 299.** Foram 1.440 quadros em repouso, com a política 7 em 1,8 GHz, a bateria entre 42,6 e 42,7 °C e o estado térmico em 0. Os dados abaixo são do relógio de CPU da thread, salvo a última linha. A coluna de variantes muda exclusivamente as rotinas da tarefa 11.

| Custo por quadro (ms) | Referência | Variantes | Diferença |
|---|---:|---:|---:|
| Tarefa 0, lógica | 43,087 | 42,688 | 0,399 |
| Tarefa 11, renderização | 18,594 | 17,164 | 1,430 |
| Executor completo | 62,015 | 60,191 | 1,825 |
| Tempo de parede | 63,423 | 61,198 | 2,226 |

As rotinas gráficas reduziram a CPU da tarefa 11 em 7,69% nesta sessão. A diferença na tarefa 0 não veio de uma troca de código de lógica. Mesmo ocultando toda a tarefa 11 atrás da 0, ainda faltariam 9,35 ms na tarefa 0 para caber em 33,33 ms sob as condições do diagnóstico. Essa conta é um limite teórico, sem estimativa de FPS a partir de contadores.

**Rastreamento da entrada.** A segunda sessão usou `logicrendercost` sem antecipação. Duas gravações do Perfetto se sobrepõem na chegada à cena 299. Não são repetições independentes. A captura de 60 s não indicou perda de dados. O intervalo máximo de exibição na entrada foi de 18,578 s com diagnóstico, sem uso no cálculo dos FPS. Os pedidos de nível finais foram 296, 301, 288 e 299. O quadro 5.644 pediu o nível 299, leu 20.972.280 bytes do cenário e levou 769 ms.

| Quadro do executor | Duração (ms) | CPU da thread (ms) | Faltas maiores | Cópia de cena (ms) | Chamada de apresentação (ms) |
|---|---:|---:|---:|---:|---:|
| 5.995 | 3.168,84 | 2.315,43 | 26.331 | 1,79 | 1,23 |
| 5.996 | 5.819,06 | 3.829,62 | 32.311 | 0 | 0,92 |
| 5.997 | 12.801,48 | 375,93 | 2.851 | 0 | 12.283,32 |
| 5.998 | 6.919,60 | 3.253,31 | 7.293 | 0 | 1,68 |

No quadro 5.997, a thread do executor dormiu 12,271 s em estado S. Outra thread do processo com nome `Unity ARM64` executou por 10,010 s e `mali-compiler` por 4,772 s. Esses tempos se sobrepõem e não podem ser somados. O contador de [pipelines gráficos criados](tools/mobile_pipelines.py) passou de 238 a 411 entre as amostras pré-apresentação dos quadros 5.900 e 6.000. Não houve registro de falha ou estado inválido. A própria chamada interna de Present somou cerca de 12,297 s em 120 quadros até o 6.000. A coincidência aponta para criação de pipelines como hipótese a testar. O tempo de GPU e a fração exata da espera devida à compilação permanecem desconhecidos. O maior consumo de memória gráfica registrado no trace foi de 2.056,96 MiB. O Android compartilha memória entre CPU e GPU, portanto não somamos esse valor ao RSS.

**Movimento com diagnóstico.** Dois trechos sucessivos de oito comandos à direita depois do ensaio de CPU terminaram na encosta. O controlador desliga as variantes de teste depois do ensaio `cost`. Os contadores de CPU permanecem ligados. Esses dados descrevem os sintomas, sem comparação direta de FPS com o perfil de jogo. Os doze quadros do executor com pelo menos 200 ms tiveram cobertura completa pelo Perfetto. O relógio da thread e a duração de escalonamento são medições distintas. Os intervalos de exibição também não correspondem necessariamente a um único quadro do executor.

| Trecho | Intervalos exibidos acima de 200 ms | Maior intervalo exibido | Quadros lentos do executor | Maior duração do executor |
|---|---:|---:|---:|---:|
| 1 | 19 de 402 | 647,53 ms | 4 | 652,61 ms |
| 2 | 16 de 342 | 415,05 ms | 8 | 344,19 ms |

Nenhum dos doze quadros lentos registrou cópias de arquivos de cenário. Nos dois trechos, não houve novo pedido de nível nem variação no contador de blocos BC7. Quatro quadros no segundo trecho tiveram entre 116 e 184 ms no caminho de apresentação. No pior quadro do primeiro trecho, 8.897, a chamada levou 0,255 ms. Foram 325,909 ms de CPU da lógica, 30,050 ms da tarefa 11 e 584 faltas maiores. O executor passou 91,705 ms em espera ininterruptível e 105,910 ms pronto para executar. O escalonador registrou 454,970 ms em execução, enquanto o relógio da thread mediu 356,466 ms. Mantivemos ambas as medidas. Os dados não indicam a que arquivo pertenciam as páginas.

**Controle virtual.** Na mesma janela, a thread da interface Android foi escalonada por 536,937 ms. Na maior pausa do executor do segundo trecho, foram 297,937 de 344,189 ms. A atividade desenha os controles por software. O [GamePad](android/managed/GamePad.java) solicitava redesenho a cada movimento do dedo. O [teste de regressão](tools/test_pad_view.py) reproduziu o problema com um e dois dedos. Mudamos apenas a decisão de redesenhar nos eventos contínuos. A leitura e o envio de cada evento continuam mesmo quando a máscara dos botões permanece igual. A direção é comparada depois que todos os dedos foram processados. A pressão inicial, a soltura e o cancelamento continuam atualizando o controle.

**Segunda compilação do APK 113.** [Código com a mudança no controle](https://github.com/relampin/ori-android-poco/commit/6058183e51c429afba7b93a059c8fa82b0035312). SHA-256 `7451a6d94e732803f83d76b677e5c7d465088bb4fffcba9c564f3614233e8924`. Verificamos a assinatura e o conteúdo do pacote. Mantivemos o mesmo código de versão para alternar entre as duas compilações por atualização, preservando os dados. O único componente alterado foi `classes.dex`. Pelo ícone, continuam ativas as rotinas 426 e 610. Os valores de FPS abaixo são do perfil experimental `logicrenderplay --stream-hints`.

| Ensaio limpo, cena 299 | A · Redesenho contínuo | B · Redesenho por mudança |
|---|---:|---:|
| FPS em repouso com as variantes | 17,390 | 17,365 |
| FPS em movimento | 17,057 | 17,092 |
| Intervalos do percurso fixo | 1.173 | 1.107 |
| Duração (s) | 68,769 | 64,768 |
| Tempo médio (ms) | 58,626 | 58,507 |
| P95 (ms) | 66,440 | 66,436 |
| P99 (ms) | 85,373 | 82,991 |
| 1% low (FPS) | 6,338 | 7,570 |
| Acima de 200 ms | 2 | 1 |
| Pior intervalo (ms) | 406,784 | 398,490 |
| Temperatura da bateria (°C) | 40,4 a 40,5 | 41,6 a 41,7 |
| Pico de RSS (KiB) | 2.329.404 | 2.327.256 |

As duas sessões confirmaram os 16 comandos. O início e o fim dependem das amostras do monitor. A frequência mediana da política 7 foi de 1,9 GHz nas duas. A bateria estava mais quente em B e houve leituras de 1,8 GHz. O estado térmico permaneceu em 0. A thread do executor ocupou 97,84% do período amostrado em B. Nenhum dos 1.107 intervalos coube em 33,33 ms. A retirada hipotética do pior quadro daria 17,182 FPS. A pausa na entrada foi de 13,822 s. A média do percurso mudou em apenas 0,035 FPS. Uma passagem por compilação é insuficiente para afirmar ganho sustentado.

**Encosta e memória.** Nos oito comandos adicionais, A teve 18 pausas acima de 200 ms em 509 intervalos e B teve 15 em 521. O pior intervalo passou de 481,633 para 340,238 ms. As duas sessões continuaram na cena 299, sem confirmar uma transição durante o movimento. Uma coleta extra do Perfetto em B ficou vazia. Os registros do Android mostram a saída do primeiro plano às 19h48min21s e o encerramento por `LOW_MEMORY` às 19h48min23s, depois dos percursos concluídos. Não há dados suficientes para atribuir o encerramento ao controle ou medir a economia da interface completa.

**Custo isolado no Poco.** O [teste fora da tela](tools/test_pad_cost.py) usa um Canvas de 2712 × 1220, eventos sintéticos e uma oportunidade de redesenho por evento. O processo de teste não conseguiu inicializar a fonte padrão. As duas condições desenharam somente as formas dos controles, sem texto. Os dez pares de imagens e a sequência de teclas coincidiram. Em 122 eventos com inversão de direção, o desenho forçado gerou 122 atualizações com 359,323 e 360,768 ms de CPU. O seletivo gerou três atualizações com 9,735 e 9,178 ms. Esses tempos excluem o compositor e o jogo. O Android pode agrupar os pedidos da interface real. Mantivemos a mudança para evitar redesenhos redundantes. Os testes no PC passaram com um e dois dedos, inversão, cancelamento e mouse em quatro tamanhos de tela.

**Próxima investigação.** Durante o movimento, medir em quais regiões de memória ocorrem as faltas de página e quais rotinas da tarefa 0 ocupam a CPU nos quadros lentos. Na entrada de área, separar o tempo de criação de pipelines das esperas internas da apresentação. Repetir o trace do controle atualizado com o jogo em primeiro plano.

**Como reproduzir.** Na raiz do projeto, com o ambiente de testes do port ativado, o APK instalado e o Poco autorizado e desbloqueado, use os comandos a seguir. `PREFIXO` representa o caminho exibido pelo coletor incluindo o hífen final. Preserve as condições de cada sessão em pastas separadas.

```powershell
python tools/poco_split_run.py logicrenderplay --stream-hints
# Abrir a mesma partida, esperar o fim da comparação e o registro PlayActive.
python tools/poco_route.py "PREFIXO"
python tools/poco_area.py "PREFIXO" --direction right
```

Em uma execução separada, use `python tools/poco_split_run.py logicrendercost` e inicie a [gravação do escalonador](tools/poco_trace.py) em outro terminal quando aparecer a cena 299. Use o PID desta execução, o serial do Poco e o prefixo do novo coletor. O teste de área termina se perder o foco, encontrar outra cena ou detectar entrada inesperada. A ferramenta recusa amostras de processos misturados. O [analisador de janelas](tools/poco_stall_trace.py) descarta quadros fora do tempo capturado e exige a cobertura completa do escalonador. Para analisar uma caminhada, grave outro trace durante o deslocamento e passe também `--area` com o JSON dessa mesma caminhada.

```powershell
python tools/poco_trace.py "PREFIXOload.perfetto" NUMERO_PID --serial SERIAL --seconds 60
# Depois da comparação instrumentada
python tools/poco_transition.py "PREFIXO" NUMERO_PID
python tools/poco_stall_trace.py "PREFIXO" "PREFIXOload.perfetto"
```

### 0.20.49 · Renderização e execução simultânea com a lógica

O APK 112 preserva o perfil do ícone com 426 e 610. SHA-256 `3cb91065588f0bb1dc4a069134bbd227c5bc42042c86289c5c6961b89bbb3db1`. O certificado coincide com o da 111. A alteração do DXVK registra a entrada e a saída do trabalhador da fila de comandos. A emissão de comandos no dispositivo, os vínculos de memória e as correções de geometryStreams permanecem como na versão anterior.

**O que pode rodar em paralelo.** O executor das tarefas 0 e 11 compartilha estado de execução, pilhas suspensas, identificadores e TLS do ambiente Win64. Executar as duas pilhas ao mesmo tempo exigiria isolar esse estado e revisar os pontos em que o jogo depende da ordem de execução. O experimento usa a thread nativa que o DXVK já mantém para consumir os comandos. O teste anterior de mover lotes de desenho para uma nova thread atingiu apenas três comandos em cerca de 10.500 por quadro.

**Seleção das funções.** Das 2.107 amostras da tarefa 11 no perfil histórico da 0.20.43, 904 apontavam para 80 funções do Unity. Ficaram fora oito funções com sincronização e sete sem leituras elegíveis. As [65 restantes](tools/render_profile.json) incluem 56 novas e nove já usadas na lógica. Juntas representam 740 amostras daquele perfil. A seleção do caminho na tarefa 11 é independente da tarefa 0, inclusive nas nove funções compartilhadas. A cobertura histórica serve para escolher o que testar. Ela não prevê a economia de tempo na 0.20.49.

| Ensaio de 1.440 quadros na cena 299 | Referência nos 360 iniciais e 360 finais | 720 centrais |
| --- | --- | --- |
| 2490, `logicrender` | 426, 610, 330 e perfil ampliado da lógica da 0.20.48 | Mesma lógica e 65 variantes gráficas |
| 2491, `logiclanes` | Todas as variantes do 2490 com o escalonador do Android | Mesmas funções com a thread de comandos DXVK limitada aos núcleos permitidos entre 4 e 6 |

Acrescentar `cost` ao modo habilita atribuição de CPU e impede a divulgação de FPS dessa sessão. Em `logiclanescost`, para cada intervalo em que a tarefa 0 está ativa, o teste lê os relógios de CPU da thread executora e da thread DXVK dentro de um intervalo monotônico. Soma o excesso positivo dos dois tempos de CPU sobre o tempo decorrido, limitado pelo menor tempo de CPU. Esse valor estima um limite inferior do trabalho simultâneo, em ms por quadro. Inclui a troca de tarefa e o custo do diagnóstico. O relógio da GPU não participa do cálculo.

A primeira tentativa sintética de fixar a lógica no núcleo 7 perdeu a afinidade por decisão do Android. O código atual preserva a escolha do sistema para a lógica. O [teste sintético](tools/test_render_lanes.c) executou dez ciclos no Poco com verificação do relógio e restauração da máscara gráfica. O ensaio 2491 exige uma única thread registrada e a mesma identidade até o fim. Se o sistema mudar a máscara, o teste é cancelado e respeita a nova decisão. A configuração temporária termina antes da última série de referência. O modo opcional `logicrenderplay` permite medir movimento depois da comparação, sem fixar afinidade.

**Verificação local.** As 594 funções tiveram IR otimizado equivalente nos oito lotes comparados, exceto o atributo de arquitetura. O ARM64 ligado usa 19.516 leituras RCpc, das quais 1.888 pertencem ao conjunto gráfico. Passaram 4.752 caminhos de seleção e 171 cenários do controlador. O ensaio sintético de estado atingiu fronteiras comparáveis em 507 funções e retornos completos em 241, sem divergência nos casos comparáveis. Entre as 65 funções gráficas, 57 tiveram comparações válidas e 33 tiveram pelo menos um retorno completo. Essa verificação é parcial.

Para reproduzir com os insumos locais já verificados, use os comandos abaixo em PowerShell. Cada coleta precisa de uma nova sessão e do mesmo save Normal a 0% no Pântano Tinteiro. Durante a comparação, mantenha os controles livres.

~~~powershell
$python = '.\.local\venv\Scripts\python.exe'
$env:ORI_COVERAGE = '1'
& $python tools/dx_android.py --trial --probe-present --lanes
& $python tools/apk.py --managed --mobile --profiled
& $python tools/test_managed.py --check
& $python tools/test_mobile_wide.py
& $python tools/test_logic_gate.py
& $python tools/test_render_lanes.py --device
& $python tools/test_managed.py --install-only
& $python tools/poco_split_run.py logiclanescost
~~~

#### Resultado da distribuição entre núcleos

Com as 65 variantes ativas de ponta a ponta, o ensaio 2491 no Poco comparou os quadros 6.841 a 8.280. Uma única thread de comandos permaneceu registrada. A leitura de `Cpus_allowed_list` confirmou os núcleos 0 a 7 para o executor e 4 a 6 para a thread de comandos durante o experimento. No último grupo de referência, ambas voltaram ao conjunto 0 a 7.

| Média por quadro com contadores | Android, 720 quadros | DXVK nos núcleos 4 a 6, 720 quadros |
| --- | ---: | ---: |
| Tempo total | 60,063 ms | 60,319 ms |
| CPU da lógica | 41,782 ms | 41,875 ms |
| CPU da preparação gráfica | 16,714 ms | 16,905 ms |
| CPU do DXVK durante a lógica | 2,072 ms | 1,505 ms |
| Sobreposição mínima estimada | 1,515 ms | 1,009 ms |

A bateria variou de 43,6 a 43,7 °C. O estado térmico informado foi zero. A política 7 apareceu a 1,8 GHz nas leituras válidas. O RSS máximo amostrado foi 2.217 MiB. O período central ficou entre o primeiro controle de 60,777 ms e o último de 59,348 ms. A diferença de 0,256 ms frente ao controle agrupado não estabelece uma regressão reproduzível. A restrição de afinidade não demonstrou benefício e permanece desativada por padrão. A sobreposição medida envolve a CPU do DXVK e a lógica. As tarefas convidadas 0 e 11 continuam cooperativas e os tempos de GPU não foram medidos.

#### Resultado da renderização em 720p

[Versão testada](https://github.com/relampin/ori-android-poco/commit/fadeb4b853521bd6a00364e90ac3464fbf1a32ec). No modo `logicrenderplay`, as 12 janelas da cena 299 cobriram os quadros 6.961 a 8.400. O contador de entradas ficou em quatro, as amostras de imagem indicaram cor e o perfil ampliado da lógica ficou ativo durante todo o ensaio. A apresentação foi medida no SurfaceFlinger, entre amostras internas de cada período, sem misturar as transições. Os temporizadores por tarefa permaneceram desligados.

| Em repouso | Intervalos exibidos | FPS | Média | P95 | 1% low | Máximo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Referências reunidas | 586 | 16,142 | 61,949 ms | 66,536 ms | 6,757 FPS | 331,938 ms |
| Variantes gráficas | 671 | 16,611 | 60,201 ms | 66,517 ms | 9,688 FPS | 116,222 ms |

O resultado central superou os controles inicial e final, de 15,962 e 16,367 FPS. A diferença de 2,91% frente aos controles reunidos inclui uma pausa de 332 ms na referência inicial. Excluindo apenas esse intervalo na análise de sensibilidade, a referência passa a 16,263 FPS e o ganho cai para 2,14%. O P95 ficou praticamente igual. A bateria variou de 44,1 a 44,2 °C e o Android informou estado térmico zero.

A CPU do executor passou de 60,492 para 58,679 ms por quadro nas janelas inteiras. São 1,813 ms poupados por quadro. Cinco janelas de cada grupo tiveram pelo menos duas leituras consistentes de 1,8 GHz na política 7. Nesse recorte, a economia de CPU do executor foi de 2,055 ms. A coleta limpa não isola o custo de CPU da tarefa 11.

#### Movimento, pausas e decisão

Após a confirmação da unidade 2490, o teste de movimento enviou 16 comandos em quatro ciclos de salto, direita, salto e esquerda. A medição cobriu os quadros 8.836 a 9.871, com o contador de entradas passando de 4 para 20. A amostra visual ao final ainda mostrava o personagem e o cenário. O jogo foi encerrado após a verificação e o APK foi mantido no aparelho.

| Movimento em 720p | Intervalos | Duração | FPS | Média | P95 | 1% low | Acima de 200 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.20.48, dois percursos anteriores | 2.090 | 129,518 s | 16,137 | 61,970 ms | 66,535 ms | 10,002 FPS | 0 |
| 0.20.49, um percurso | 1.035 | 64,693 s | 15,999 | 62,505 ms | 74,708 ms | 4,346 FPS | 4 |

A bateria marcou de 44,2 a 44,3 °C durante o percurso, frente a 43,0 a 43,1 °C na medição histórica. O estado térmico informado foi zero. A frequência mediana das políticas 0, 4 e 7 foi de 0,7, 1,8 e 1,8 GHz. O RSS máximo amostrado foi de 2.349 MiB. O executor acumulou CPU por 96,22% do período amostrado e 193 ms em fila de execução em 64,445 s. Houve somente um intervalo de até 33,33 ms. A amostra é insuficiente para o 0,1% low.

As quatro pausas duraram 357, 432, 423 e 315 ms. O tempo entre quadros prontos foi de 362, 431, 414 e 317 ms, seguido de 4 a 19 ms até a exibição. A demora já estava presente antes de o quadro ficar pronto. É preciso separar CPU, acesso a dados e GPU para atribuir a causa. Mesmo retirando esses quatro intervalos, a média seria de apenas 16,322 FPS.

Também houve uma pausa durante a entrada do save, antes da comparação. O mesmo histórico de apresentação registrou intervalos de 14,644 s no primeiro processo e 15,142 s no segundo. No primeiro, o quadro de execução 5.742 demorou 12,103 s, com 146 ms de CPU do executor. Os dois quadros anteriores tiveram 22.339 e 9.775 faltas de página principais. Esses sinais podem orientar o rastreamento do carregamento, sem atribuir a pausa a uma causa já comprovada.

**Decisão.** O perfil do ícone continua com 426 e 610. As variantes gráficas são opcionais e a afinidade especial fica restrita ao ensaio 2491. O ganho em repouso e a comparação histórica com temperaturas diferentes ainda não demonstram benefício em movimento. O próximo controle é repetir o mesmo percurso com `logicwideplay` e `logicrenderplay` na mesma versão, alternando a ordem com temperaturas próximas. Usar `logicrendercost` em sessão separada para atribuir a economia ao trabalho de cada tarefa. A lógica sozinha permanece acima dos 33,33 ms disponíveis para o quadro inteiro.

### 0.20.48 · Tarefa principal do Unity e do GameAssembly

**APK 111 instalado e testado no Poco.** O SHA-256 é `e4eeec7ba4bbcaf328cb1ce5b9d6c656b47e710f79e58545560fb5cd9c15f711`. A assinatura e a biblioteca DXVK coincidem com as da 0.20.47. Pelo ícone, permanecem as rotinas 426 e 610. A 330 e as novas variantes exigem um ensaio explícito.

#### Escolha das funções

O perfil da tarefa 0 da 0.20.43 contém 4.224 amostras em 720 quadros, de 7.321 a 8.040. Foi possível associar 898 funções à tradução local. A triagem separou 43 sem leituras candidatas, 43 com sincronização explícita ou estado estático e seis com tratamento próprio. A primeira montagem com 806 funções foi descartada porque redirecionava uma entrada de recuperação de exceção. A revisão cruzou as tabelas de exceções dos dois módulos com a seleção e retirou 268 funções, incluindo os respectivos pontos de recuperação.

| Módulo | Funções recompiladas | Amostras históricas nas funções |
| --- | ---: | ---: |
| Unity | 439 | 1.934 |
| GameAssembly | 99 | 125 |
| Total | 538 | 2.059 |

A cobertura de 48,7% do perfil inclui o tempo de instruções que permanecem iguais. A frequência de execução pode ter mudado desde a 0.20.43. As 17.742 instruções de leitura RCpc são uma contagem estática na biblioteca final.

O [compilador das variantes](tools/mobile_wide.py) usa uma [lista de índices](tools/logic_profile.json) e confere o hash das funções e declarações. Com `ORI_COVERAGE=1`, a montagem `python tools/apk.py --managed --mobile --profiled` compila os corpos em objetos separados, com `-O1` ou `-O2` e `-march=armv8-a+rcpc`. Parte do GameAssembly também passa a usar otimização de compilador. O ensaio mede o efeito conjunto desse lote. A comparação dentro do APK compartilha o custo dos seletores. Comparar também a abertura normal com a versão anterior para detectar uma regressão nesse custo.

#### Verificações locais

- [Código intermediário](tools/test_wide_ir.py) · Em oito lotes, a saída LLVM otimizada de cada uma das 538 variantes coincidiu com a compilação sem RCpc no mesmo nível de otimização, descontado apenas o atributo de arquitetura. Isso preservou 17.779 leituras com aquisição e 12.051 escritas com liberação nessa etapa.
- [Biblioteca ARM64](tools/test_mobile_wide.py) · 538 destinos na tabela, 3.228 caminhos de seleção, nenhuma interseção com os caminhos de exceção identificados. Passaram as verificações de 22 entradas de exceção e dos tratamentos originais das cenas 2, 5, 8 e 70.
- [Comparação de estado](tools/test_wide_state.py) · Em 3.228 pares de entradas sintéticas, 721 chegaram ao retorno e 1.221 à mesma chamada externa, sem divergência na memória e no estado do processador simulado. Foram 458 funções com alguma comparação e 210 com pelo menos um retorno completo. Ficaram inconclusivos 1.249 pares por dados ausentes ou limite de execução e 37 por chegarem a limites diferentes. O ensaio não cobre uma partida completa nem a ordem de memória entre núcleos.
- [Leitura da 323](tools/test_mobile_scan.py) · A opção `--wide` comparou 600 casos da nova função com a referência. Também passaram as verificações da [330 e da 426](tools/test_mobile_logic.py) com `--linked`, as 147 sequências de ativação e 87 testes das ferramentas de coleta.

#### Lógica no Poco em 17/12/2026

Código [0717e9c](https://github.com/relampin/ori-android-poco/commit/0717e9c5a6363337619bd98aa8a2821b3330c4c9), APK 111 instalado por atualização. A sessão `logicwidecost` comparou do quadro 6.840 ao 8.280 da cena 299, com as rotinas 426, 610 e 330 ativas nas duas condições. A primeira entrada na cena ficou temporariamente preta durante o carregamento, com o contador em 5.689. A imagem já tinha voltado antes do início do ensaio. Uma entrada extra ocorreu no aquecimento. O contador permaneceu em cinco durante as 12 janelas. Os dois módulos sinalizaram atividade nas seis janelas centrais.

| Média por quadro | Controle inicial | 538 variantes | Controle final | Controles reunidos |
| --- | ---: | ---: | ---: | ---: |
| CPU da tarefa 0 | 46,767 ms | 41,405 ms | 46,349 ms | 46,558 ms |
| CPU da tarefa 11 | 17,883 ms | 17,923 ms | 17,854 ms | 17,869 ms |
| CPU do executor | 64,952 ms | 59,635 ms | 64,513 ms | 64,733 ms |

A tarefa 0 poupou **5,153 ms por quadro (11,07%)**. As médias das seis janelas com as variantes ficaram entre 40,949 e 42,202 ms. Os controles variaram de 46,010 a 47,400 ms. A variação da tarefa 11 foi de +0,054 ms. A lógica sozinha ainda excedeu em 8,07 ms o orçamento total de 33,33 ms.

A bateria ficou entre 42,4 e 42,5 °C, com estado térmico 0. A frequência mediana observada na política 7 foi de 1,80 GHz. Considerando apenas janelas com pelo menos duas amostras na mesma frequência, a economia ficou em 5,239 ms (seis controles e cinco janelas otimizadas). A diferença para os 44,814 ms da 0.20.47 foi de 3,409 ms (7,61%). A medição anterior teve 1,90 GHz e bateria entre 41,1 e 41,3 °C. A comparação dentro da mesma execução dá a estimativa mais direta do efeito do lote. As frequências amostradas não identificam onde o executor rodou.

#### Movimento em 720p sem temporizadores por tarefa

O processo de `logicwideplay` carregou a mesma partida Normal a 0% no Pântano Tinteiro. A comparação em repouso foi **descartada**. A contagem de entradas passou de seis a doze no último controle. A fase independente de movimento começou após o quadro 8.400, com três leituras estáveis de cena, imagem e entradas, além da confirmação de atividade da unidade 2480. Cada coleta pelo SurfaceFlinger teve quatro ciclos de salto, direita, salto e esquerda. O contador foi de 12 a 28 na primeira e de 41 a 57 na terceira. A segunda tentativa teve entradas adicionais e foi interrompida. Seus intervalos ficaram fora do cálculo.

| Percurso | Intervalos | Duração | FPS | Média | P95 | 1% low | Máximo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Primeiro | 1.055 | 64,850 s | 16,268 | 61,470 ms | 66,484 ms | 10,043 FPS | 198,729 ms |
| Terceiro | 1.035 | 64,668 s | 16,005 | 62,481 ms | 66,676 ms | 10,353 FPS | 132,752 ms |
| Intervalos reunidos | 2.090 | 129,518 s | **16,137** | **61,970 ms** | 66,535 ms | 10,002 FPS | 198,729 ms |

Nenhum intervalo ficou dentro de 33,33 ms ou passou de 200 ms nos percursos válidos. A pausa na entrada da cena foi anterior a essas medições. A amostra ficou abaixo dos 5.000 intervalos exigidos pelo coletor para o 0,1% low. A bateria marcou 43,0 e 43,1 °C, com estado térmico 0 e política 7 em 1,80 GHz nas amostras. As medianas da memória residente foram de 2.350 e 2.286 MiB. O executor registrou 98,27% e 98,34% de tempo de CPU nos intervalos de amostragem de sua thread. A ocupação da GPU não foi medida.

O personagem começou em posições diferentes. Faltou um percurso de controle com as 538 variantes desligadas nas mesmas condições. A média histórica de 15,664 FPS na 0.20.47 teve outra frequência e outras posições. A economia de CPU foi confirmada na comparação parada. Para decidir se a variante deve virar padrão, o próximo teste é alternar `logicmainplay` e `logicwideplay` em movimento a partir da mesma posição e registrar as pausas na entrada da cena separadamente.

#### Como repetir na 0.20.48

1. Após a carga, atualizar preservando o save, confirmar 1280 × 720, carregar o mesmo ponto do Pântano Tinteiro e registrar a temperatura. Repetir o controle pelo ícone e conferir a imagem, o movimento e o salto.
2. Rodar `python tools/poco_split_run.py logicwidecost` em sessão separada para medir CPU por quadro das tarefas 0 e 11. Descartar os FPS instrumentados. O ensaio 2480 mantém 426, 610 e 330 nas 12 janelas de 120 quadros. As três primeiras e as três últimas usam a referência. As seis centrais ativam as variantes só na tarefa 0. O coletor exige sinais de ambos os módulos nas janelas centrais e de nenhum nos controles. Esses sinais confirmam atividade por módulo e não contam chamadas individuais.
3. Rodar `python tools/poco_split_run.py logicwideplay` sem medidores de CPU. Depois da comparação em repouso, aguardar `PlayActive` da unidade 2480 e usar `python tools/poco_route.py PREFIXO --play-pid PID`. Repetir com `logicmainplay` para o controle em movimento, no mesmo ponto e em condição térmica semelhante.
4. Conferir a distribuição dos tempos de quadro, travamentos acima de 200 ms, estabilidade da imagem, carregamento e transições. Manter o teste opcional até confirmar benefício reproduzível. A meta continua em 33,33 ms por quadro.

### 0.20.47 · Rotina 330 com a 426 e a 610 ativas

Código [9721af1](https://github.com/relampin/ori-android-poco/commit/9721af17fc8b83abed1c6392f7e652a3985356af), APK ARM64 110, SHA-256 `3a698b29404790bbd967901c2fd70b0d9d97ace318d504716083e9c7bfd16a2a`. A instalação por atualização preservou a partida. A assinatura e a biblioteca DXVK coincidem com a 0.20.46, incluindo a correção de `geometryStreams`.

Ao abrir pelo ícone no POCO X6 Pro em 720p, o modo `logicsteady` ativa a 426 com seu chamador na tarefa 0 e a preparação da 610 na tarefa 11. A ativação exige suporte a RCpc, aquecimento na cena 299, uma amostra de imagem com cor e continuidade na apresentação. A troca de cena ou a perda dessas condições interrompe as otimizações. A nova 330 fica restrita aos ensaios explícitos.

A [variante da 330](tools/mobile_main.py) abrange a função inteira. O gerador restaura a ordem de quatro pares de instruções e confere as 2.230 instruções e as referências externas. A única diferença permitida são 151 leituras de aquisição com LDAPR em lugar de LDAR. Os testes locais verificaram a cópia da 330 em 1.152 casos e a 426 em 1.920. A emulação desses trechos não cobre todas as chamadas nem a sincronização entre tarefas no jogo.

#### Comparação em repouso sem temporizadores por tarefa

A primeira coleta parou no aquecimento, no quadro 6.207. O processo continuou vivo. O coletor retomou a leitura antes da comparação, com superfície de 1280 × 720 e RCpc ativo desde o quadro 7.001. As 12 janelas de 120 quadros, de 7.200 a 8.640, tiveram contador de entradas fixo em 9. A 426 e a 610 ficaram ligadas em todas. Apenas as seis janelas centrais ativaram a nova 330.

| Cena 299 | Intervalos | Duração | FPS | Quadro médio | P95 | 1% low | Máximo |
|---|---:|---:|---:|---:|---:|---:|---:|
| 426 + 610, controles reunidos | 600 | 36,29 s | 16,536 | 60,476 ms | 66,455 ms | 12,237 | 107,892 ms |
| 426 + 610 + 330 | 628 | 36,44 s | 17,232 | 58,031 ms | 66,416 ms | 14,502 | 83,032 ms |

Os controles antes e depois marcaram 16,458 e 16,633 FPS. A média da variante superou a referência em 4,21%. O tempo médio caiu 2,445 ms e o P95 mudou menos de 0,04 ms. A bateria ficou entre 39,8 e 39,9 °C e o estado térmico em 0. Nas janelas com amostras constantes de 2,10 GHz na política 7, a CPU do executor caiu 2,36 ms. A frequência amostrada não identifica em qual núcleo o executor rodou durante todo o quadro.

#### Movimento no mesmo APK

| Configuração | Intervalos | Duração | FPS | Quadro médio | P95 | 1% low | Máximo | Acima de 200 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 426 + 610 + 330, primeira posição | 1.032 | 64,76 s | 15,936 | 62,751 ms | 66,650 ms | 7,893 | 248,969 ms | 1 |
| 426 + 610 + 330, segunda posição | 997 | 64,78 s | 15,392 | 64,971 ms | 74,717 ms | 9,715 | 116,173 ms | 0 |
| 426 + 610, pelo ícone, sessão longa | 880 | 64,68 s | 13,606 | 73,496 ms | 74,795 ms | 1,801 | 2.158,360 ms | 4 |

Cada rodada incluiu 16 comandos em quatro ciclos de salto, direita, salto e esquerda. Nas duas com a 330 experimental, o contador passou de 9 a 25 na primeira e de 47 a 63 na segunda. As entradas manuais entre as rodadas deslocaram Ori. Os 2.029 intervalos das duas posições somaram 129,535 s, com 15,664 FPS e 63,842 ms em média. Nenhum coube em 33,33 ms. A mediana da política 7 foi de 1,90 GHz nas duas rodadas, com bateria de 39,9 a 40,4 °C e estado térmico 0. A referência histórica de 16,369 FPS e 61,091 ms na 0.20.46 tinha mediana de 2,10 GHz. Essa comparação entre sessões não isola o efeito da 330.

No primeiro percurso, o pico apareceu 9,145 s após o início. O intervalo entre quadros prontos chegou a 251,299 ms, com 10,137 ms do segundo até a exibição. A espera já existia antes da apresentação final. Esses sinais não separam CPU e GPU. O 0,1% low exige pelo menos 5.000 intervalos pelo critério do coletor.

#### Abertura normal e sessão prolongada

A primeira abertura pelo ícone alcançou o quadro 4.416 do menu antes do desligamento do PC. Na nova abertura, a unidade 2471 entrou no quadro 7.080 e confirmou 426 e 610 na cena 299 no 7.200. A coleta do primeiro percurso foi interrompida depois de um comando. O jogo permaneceu aberto no Poco durante outra reinicialização do PC. O log original confirmou a resolução e a identidade do apresentador. A retomada verificou quatro confirmações consecutivas, três leituras estáveis e o mesmo processo. Não há registro contínuo das duas horas de intervalo.

O percurso novo começou no quadro 119.786 e terminou no 120.667. O contador passou de 5 a 21 e a ativação foi confirmada até o quadro 120.720. A bateria marcou 43,5 a 43,6 °C, o estado térmico foi 0 e todas as leituras da política 7 indicaram 1,80 GHz. O RSS máximo observado foi 2.394 MiB. A temperatura, a frequência e a posição no cenário diferiram das outras rodadas. **A diferença entre 13,61 e 15,94 FPS não mede o ganho da 330.** O teste controlado disponível é o de repouso.

Das quatro pausas acima de 200 ms, as maiores duraram 2,158 e 1,594 s. Os intervalos entre sinais de quadro pronto foram 2,164 e 1,601 s. Nos 120 quadros encerrados no 120.480, o tempo de CPU do executor fora de `Present` passou de 8,026 s na janela anterior para 11,302 s, aumento de 3,276 s. O tempo total em `Present` foi de 200 ms nessa janela. A próxima investigação deve localizar as funções que consumiram CPU nesses quadros, separando lógica, preparação do desenho e demais tarefas. O diagnóstico em repouso não reproduziu essas pausas.

As leituras de `schedstat` desta rodada apontaram mais CPU que o tempo estimado pelas linhas periódicas `Live`. A coleta usou relógios desalinhados. Descartamos essa estimativa auxiliar. O [coletor](tools/poco_frames.py) agora registra o relógio do aparelho antes e depois da leitura e rejeita dados incompatíveis. O cálculo independente pelos intervalos de apresentação confirmou os mesmos 13,606 FPS.

#### Diagnóstico de CPU na mesma versão

Na execução separada de `logicmaincost`, os quadros 6.840 a 8.280 tiveram quatro entradas constantes, temperatura de bateria de 41,1 a 41,3 °C e estado térmico 0. A posição de Ori mudou entre as sessões. A comparação abaixo usa apenas os tempos de CPU da execução instrumentada.

| Tarefa | 426 + 610 | 426 + 610 + 330 | Economia por quadro |
|---|---:|---:|---:|
| Lógica principal, tarefa 0 | 47,304 ms | 44,814 ms | 2,490 ms |
| Preparação do desenho, tarefa 11 | 17,277 ms | 17,306 ms | −0,030 ms |
| Total da thread do executor | 64,883 ms | 62,430 ms | 2,453 ms |

A lógica consumiu 47,310 ms antes e 47,298 ms depois do trecho de teste. A economia média de 5,26% na tarefa 0 foi de 5,40% ao restringir a comparação às janelas com leituras constantes de 1,90 GHz na política 7. Não houve quadros do executor de 130 ms ou mais nas 12 janelas. A preparação do desenho continua dividindo a thread do executor com a lógica.

#### Pausa ao entrar na cena 299

Antes do ensaio, nos quadros 5.487 a 6.687, o executor registrou 12 pausas acima de 200 ms. Todas coincidiram com faltas maiores de página. O quadro 5.636 demorou 2,369 s, com 1,978 s de CPU e 8.413 faltas maiores. O quadro 5.637 demorou 11,659 s, com 122 ms de CPU e 131 faltas maiores. O contador permaneceu em 5.636 durante três leituras.

Na janela de 120 quadros encerrada no 5.640, [Present](android/dx_guest.cpp) acumulou cerca de 11,544 s e consumiu 13,92 ms de CPU do executor. A janela com mais tempo acumulado na chamada durante a entrada na cena também chegou a 10,425 s na execução limpa da 0.20.47 e a 10,713 s na 0.20.46. Na abertura pelo ícone da 0.20.47, a janela encerrada no quadro 5.760 acumulou 11,604 s. As médias por janela não identificam a chamada individual, o recurso ou a duração da GPU. A 330 experimental ainda estava desligada nessa fase. Convém medir as esperas de apresentação por quadro durante a transição antes de alterar o DXVK.

#### Como repetir na 0.20.47

1. Com o jogo fechado, executar `python tools/poco_split_run.py logicmainplay`. Abrir o save Normal a 0% no Pântano Tinteiro e deixar os controles livres. Conferir `conditions.json` e o registro `PlayActive` da unidade 2470 depois das 12 janelas.
2. Conferir a posição de Ori e aguardar três leituras estáveis. Executar `python tools/poco_route.py PREFIXO --play-pid PID` com o prefixo e o processo exibidos na primeira etapa. Os toques dependem da tela original de 2712 × 1220 e dos controles na posição padrão.
3. Em sessão separada, executar `python tools/poco_split_run.py logicmaincost` e repetir a abertura do save para medir CPU por tarefa. Excluir os FPS desta sessão da comparação limpa.
4. Para o controle em movimento, abrir pelo ícone, carregar a mesma partida e confirmar `PlayActive` com unidade 2471. Usar `python tools/poco_route.py PREFIXO --steady-pid PID` com um prefixo de saída próprio. O [coletor](tools/poco_route.py) verifica resolução, processo, atividade das rotinas e ausência de temporizadores antes do percurso.
5. Se o registro inicial já saiu do log do Android, a opção `--launch-log ARQUIVO.log` aceita uma captura da abertura original do mesmo processo. A nova rodada só começa após verificar a identidade e as confirmações recentes. Não juntar uma captura incompleta com outra rodada.

**A 0.20.46 registrou 16,37 FPS em movimento com as rotinas 426 e 610 ativas.** O tempo médio entre exibições ficou em 61,09 ms. Para sustentar 30 FPS, cada quadro precisa caber em 33,33 ms. Todos os intervalos medidos excederam esse limite.

### 0.20.46 · Dois percursos no Pântano Tinteiro em 17/12

APK de código 109, SHA-256 `04bfd72472b187099c00785bb7ab448dc22264ebbac660b9f2756e81f571d405`, verificado diretamente no Poco. A superfície do jogo foi de 1280 × 720. O modo experimental `logicduoplay` combinou a rotina 426 e seu chamador na tarefa 0 com a cópia de buffers da 610 na tarefa 11. A variante 330 permaneceu desligada.

| Movimento em 720p | Intervalos | Duração | FPS | Quadro médio | P95 | 1% low | Pico | Acima de 200 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.20.46 · primeira rodada | 1.123 | 68,62 s | 16,366 | 61,10 ms | 66,49 ms | 10,179 | 140,88 ms | 0 |
| 0.20.46 · segunda rodada | 1.060 | 64,74 s | 16,372 | 61,08 ms | 66,50 ms | 12,260 | 99,93 ms | 0 |
| **0.20.46 · duas rodadas** | **2.183** | **133,36 s** | **16,369** | **61,09 ms** | **66,49 ms** | **10,862** | **140,88 ms** | **0** |
| 0.20.45 · padrão em 16/12 | 755 | 64,70 s | 11,669 | 85,70 ms | 107,98 ms | 5,021 | 307,27 ms | 3 |

Cada percurso teve quatro ciclos de salto, direita, salto e esquerda. A medição reuniu apenas intervalos do SurfaceFlinger dentro de cada percurso. A média e o 1% low foram calculados sobre os intervalos originais, excluindo a pausa entre rodadas. A amostra é insuficiente para o 0,1% low. Não houve coleta Perfetto, amostragem de funções ou relógios por tarefa durante esses percursos. O tempo de GPU por quadro continua sem medição.

**O comparativo em repouso foi descartado.** O contador de entradas mudou de 14 para 22 durante a comparação dos quadros 6.360 a 7.800 do processo 25590. O modo de partida começou no 7.920 e confirmou atividade das duas rotinas a cada 120 quadros até depois dos dois percursos. O [coletor](tools/poco_route.py) verificou a cena 299 e três leituras estáveis antes de cada rodada independente. Os quadros 8.616 a 9.741 registraram 22 → 38 entradas, e os quadros 10.854 a 11.915 registraram 39 → 55. No intervalo entre as rodadas, duas capturas confirmaram Ori no ar e de volta à plataforma.

A diferença de 40,3% sobre a média da 0.20.45 é uma comparação histórica. Na 0.20.46, a bateria variou de 39,5 a 40,0 °C e a frequência mediana da política 7 foi de 2,10 GHz. Na 0.20.45, foram 41,7 °C e 1,90 GHz. O estado térmico ficou em 0 nas duas versões. A diferença entre sessões não permite atribuir todo o ganho às otimizações. A ausência de picos acima de 200 ms nestes dois percursos também não garante a eliminação dos travamentos. O próximo controle útil é repetir o mesmo percurso com as rotinas desligadas no mesmo APK e em condições térmicas próximas.

### 0.20.46 · Lógica principal e intervalos lentos no Poco

#### Retomada no Poco com o APK 04bfd724

O instalador verificou o SHA-256 no aparelho após a atualização e preservou o save Normal a 0% no Pântano Tinteiro. No processo 15493 a rotina 426 e seu chamador ficaram ativos em seis janelas centrais. O experimento começou no quadro 6.120 e terminou no 7.560. Os controles permaneceram nas quatro entradas necessárias para abrir a partida. O SurfaceFlinger mediu os intervalos internos de cada trecho. Os tempos por tarefa e a captura Perfetto ficaram desligados.

| Trecho a 1280 × 720 em repouso | Intervalos | Duração | FPS | Média | P95 | P99 | 1% low | Maior intervalo |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Controles da 426 reunidos | 628 | 48,28 s | 13,007 | 76,88 ms | 99,66 ms | 116,18 ms | 7,738 | 149,43 ms |
| 426 com chamador | 667 | 48,42 s | 13,775 | 72,60 ms | 91,33 ms | 116,24 ms | 6,249 | 232,50 ms |

Os controles antes e depois marcaram 13,090 e 12,924 FPS. A média melhorou 5,9%, mas o 1% low caiu. A variante registrou dois intervalos de 232,44 e 232,50 ms. O tempo entre quadros prontos foi de 238,82 e 236,25 ms. Os picos reapareceram mesmo com a cópia experimental da 610 desligada. Nenhum controle passou de 200 ms. A bateria foi de 36,9 a 38,3 °C e o estado térmico ficou em 0. O RSS mediano foi de 2.122 MiB. A política 7 marcou 2,10 GHz em 11 janelas comparáveis. A primeira teve amostras mistas ou insuficientes. Faltam intervalos para o 0,1% low.

#### CPU e pausas no segundo diagnóstico da 426

O processo 24139 registrou 1.440 quadros entre 6.960 e 8.400, com 407.884 chamadas na variante. O controle inicial marcou 49,289 ms de CPU por quadro da tarefa 0 e o final 49,359 ms. O controle combinado marcou 49,324 ms e a variante 43,319 ms, uma redução de 6,005 ms (12,2%). A tarefa 11 passou de 25,635 para 25,821 ms. O executor passou de 75,230 para 69,438 ms. Bateria de 39,6 a 39,7 °C, estado térmico 0 e política 7 a 2,10 GHz nas 12 janelas.

A captura do Perfetto durou 59,989 s, sem perda de eventos. O executor ficou em execução durante 59,46 s. Os 630 intervalos de apresentação internos do teste tiveram cobertura da captura. O maior foi de 157,67 ms. A média registrada de memória gráfica foi 1.934,66 MiB, o RSS médio de 2.150,78 MiB e a memória em swap de 471,60 MiB. Esses contadores não devem ser somados. O tempo de GPU por quadro não foi medido.

No quadro 7.684 do executor, a duração de 171,847 ms incluiu 124,931 ms de CPU pelo relógio da thread. A lógica usou 86,844 ms, a renderização 23,690 ms e as demais tarefas 14,396 ms. Houve 237 faltas de página maiores e 165 menores. O [analisador](tools/poco_trace_windows.py) cruza o intervalo do próprio executor com o escalonador e mantém em separado a duração entre exibições. Para esse intervalo ele apurou 133,699 ms em execução, 26,749 ms em espera ininterruptível e 11,398 ms pronto para executar. O tempo em execução divergiu do relógio de CPU em 8,768 ms.

No aquecimento, antes da comparação, o quadro 6.889 demorou 238,802 ms e registrou 337 faltas maiores. Os dois picos de 232 ms do teste sem instrumentação não ocorreram no diagnóstico. As faltas são uma pista para investigar a memória. A captura não permite atribuir os dois picos a um arquivo ou a uma rotina específica.

#### Como repetir o teste de movimento

O processo 25903 iniciou `logicduoplay` com o mesmo save. O USB foi desconectado depois do quadro 7.285. O primeiro controle havia começado no quadro 7.200 e a variante só seria ativada após o 7.560. A gravação não contém uma janela completa de 120 quadros. Não há medida das rotinas combinadas nem de movimento nessa execução.

1. Com o app fechado, executar `python tools/poco_split_run.py logicduoplay`. Abrir o save Normal a 0% do Pântano Tinteiro. Não tocar nos controles durante as 12 janelas. Esperar a criação de `conditions.json`.
2. Manter o jogo em primeiro plano e aguardar `PlayStart` no log `OriJobs` do processo. Ele aparece 120 quadros após `LogicEnd`. Esperar a próxima linha `Live` na cena 299 antes de iniciar o percurso. Conferir se Ori está na plataforma e se o controle direcional e o botão Espaço estão visíveis na configuração padrão.
3. Executar `python tools/poco_route.py PREFIXO` com o caminho impresso no primeiro passo até o hífen anterior a `conditions.json`. A [ferramenta de percurso](tools/poco_route.py) requer o Poco 2712 × 1220 desbloqueado e o mesmo processo do teste. O render continua em 1280 × 720. São quatro ciclos de salto, direita, salto e esquerda, com intervalo planejado de 3,9 s entre ações. O coletor exige a confirmação da última janela de atividade e 16 entradas na cena 299. A captura fica em `movement.jsonl`, com os resultados em `movement.json`.
4. Conferir visualmente o personagem, o salto e a aterrissagem após a coleta. Os contadores de comandos não comprovam a animação. Uma interrupção ou troca de processo exige uma nova rodada. Não somar dados de processos diferentes para preencher lacunas.

Se a comparação em repouso for rejeitada por comandos, a etapa de movimento pode ser medida separadamente depois da confirmação de `PlayActive` e de três leituras estáveis. Usar `python tools/poco_route.py PREFIXO --play-pid PID` no processo original com os logs preservados. A ferramenta valida o modo de teste, a superfície, a cena e a atividade das duas rotinas. Ela não recupera nem atribui FPS à etapa em repouso. Para uma segunda rodada no mesmo processo, repetir esse comando. Os arquivos recebem sufixos numéricos para preservar as capturas anteriores.

#### O que o perfil permitiu testar

No perfil da 0.20.43, a função da unidade 426 e seu chamador somaram 711 das 4.224 amostras da tarefa principal. Naquela versão, especializar apenas o laço interno não trouxe ganho reproduzível. A [nova compilação](tools/mobile_pair.py) seleciona as duas funções uma vez na entrada do chamador. As quatro chamadas internas vão direto à variante. A verificação das 2.834 instruções do chamador e das 139 da rotina interna permite somente a substituição de 161 e 6 leituras de aquisição por RCpc. As barreiras explícitas e as escritas foram mantidas. O teste exige um aparelho com suporte a RCpc, cena 299 estável, imagem recente, tarefa principal 0 e apresentação pela tarefa 11. O retorno ao caminho anterior ocorre também em caso de mudança de cena, apresentador ou sequência de quadros.

No PC, [288 execuções ARM64](tools/test_mobile_pair.py) compararam memória, registradores e pilha da rotina original e do seletor com 32 chamadas por execução, cobrindo os dois primeiros locais de chamada do caminho sintético. Os outros dois foram verificados pelas referências do objeto compilado. Os testes com e sem a biblioteca empacotada das unidades 330 e 426 continuaram passando. O APK do commit `fcb18dc` tem código 109 e SHA-256 `d8146216bce1d91a198fb204c692606261da7ffe0040ea94ca879e128462b91f`. A 0.20.45 está preservada localmente. O APK da 0.20.46 manteve assinatura, biblioteca DXVK e correção de `geometryStreams`.

#### Tarefa 0 no diagnóstico

A execução `logicpaircost` começou após o quadro 7.080 e terminou no 8.520. Os controles de 360 quadros antes e depois consumiram 49,18 e 49,32 ms de CPU por quadro na lógica. A referência combinada ficou em 49,25 ms. No meio, 410.194 chamadas passaram pela via RCpc em 720 quadros e a lógica consumiu 43,55 ms. **Economia de 5,70 ms por quadro (11,58%).** A tarefa de renderização passou de 25,76 para 25,91 ms e a CPU total do executor de 75,29 para 69,74 ms. A política 7 marcou 2,10 GHz nas amostras das 12 janelas. Bateria de 39,8 a 40,0 °C, estado térmico 0.

#### Investigação de pausas

O diagnóstico marca intervalos de pelo menos 130 ms entre quadros do executor com os relógios de parede e CPU da thread. O [cruzamento com Perfetto](tools/poco_trace_windows.py) usa os relógios MONOTONIC e BOOTTIME do rastreamento para comparar os intervalos do SurfaceFlinger com o tempo em cada estado da thread do Unity. A ferramenta rejeita perdas, mudanças de base de tempo superiores a 1 ms e intervalos incompletos. O tempo de CPU entre apresentações não identifica o trabalho de uma única chamada de renderização.

| Trecho com Perfetto | Intervalos cruzados | Maior intervalo | Thread executando nesse intervalo | Acima de 200 ms |
|---|---:|---:|---:|---:|
| 0.20.45 · cópia de renderização | 660 de 660 | 123,86 ms | 114,70 ms | 0 |
| 0.20.46 · lógica 426 e chamador | 685 de 685 | 149,45 ms | 136,28 ms | 0 |

Os rastreamentos duraram 57 e 60 segundos sem perda de eventos. A thread do Unity executou durante 56,35 e 58,86 segundos. O maior intervalo em cada captura foi dominado por execução na CPU. Nenhum deles reproduziu os três intervalos de 207 a 282 ms da 0.20.45. Durante a carga da 0.20.46 houve pausas de 2,43 e 2,84 s nos quadros 5.843 e 5.844, antes das otimizações. Os dados dessas capturas ficam separados dos testes de FPS.

#### Em que momento apareceram os três picos da 0.20.45

A opção `python tools/poco_trace_windows.py PREFIXO --display-only` analisa as duas coletas existentes de FPS. O [FrameTracker do Android](https://android.googlesource.com/platform/frameworks/native/+/refs/heads/main/services/surfaceflinger/FrameTracker.cpp#170) registra o instante solicitado, o instante de apresentação e o instante em que o quadro ficou pronto. Para cada intervalo superior a 200 ms, foram comparados os mesmos dois quadros nas duas últimas colunas. O analisador recusa registros conflitantes e descarta tempos de prontidão ausentes, pendentes ou fora de ordem.

| Execução de 720p | Intervalo entre exibições | Intervalo entre quadros prontos | Do segundo quadro pronto à exibição |
|---|---:|---:|---:|
| 1 · cópia 610 | 257,311 ms | 257,437 ms | 3,522 ms |
| 1 · cópia 610 | 282,264 ms | 279,486 ms | 9,858 ms |
| 2 · cópia 610 | 207,374 ms | 213,082 ms | 6,884 ms |

Nos três episódios, o atraso já aparecia antes de o quadro ficar pronto. Isso desloca a investigação para a produção do quadro, que inclui trabalho na CPU, esperas e trabalho gráfico. O intervalo entre quadros prontos não mede a duração da GPU. A coleta de [estatísticas do escalonador](https://docs.kernel.org/scheduler/sched-stats.html) a cada quatro segundos é muito espaçada para atribuir a espera a um quadro. Como esses ensaios eram de FPS, não há uma captura simultânea do Perfetto que permita distinguir essas causas.

Na compilação seguinte, o modo de diagnóstico registra os tempos das tarefas 0, 11 e demais tarefas em cada quadro de pelo menos 130 ms, além dos contadores de faltas de página e de trocas de contexto. A [leitura dos acumuladores](android/managed/worker_cost.h) reutiliza o relógio da thread, inclui o tempo desde a última troca e preserva os totais por janela. O tempo não atribuído inclui o custo do relatório na virada de janela. A coleta marca contagens indisponíveis com `-1`. O relógio do executor e os instantes de exibição têm limites diferentes. Comparar os registros pelo tempo e manter a distinção entre os dois.

#### FPS e limite da primeira rodada

O processo 16631 do APK `fcb18dc` usou `logicpair` sem amostrador, Perfetto ou temporizadores de tarefas. A contagem de comandos passou de 4 para 6 no registro do quadro 8.448 e para 8 no 8.494. O analisador rejeitou a rodada completa. Os trechos abaixo terminam antes da mudança e não entram como resultado confirmado de FPS.

| Trecho em 720p | Quadros delimitadores | Intervalos | Duração | FPS | Maior intervalo |
|---|---:|---:|---:|---:|---:|
| Controle inicial | 7.233 a 7.550 | 316 | 24,17 s | 13,072 | 141,05 ms |
| Par 426 | 7.606 a 8.237 | 630 | 44,44 s | 14,177 | 107,90 ms |
| Controle final parcial | 8.293 a 8.400 | 105 | 8,02 s | 13,094 | 99,90 ms |

O 1% low no trecho experimental foi 9,922 FPS. Os trechos de controle isolados não atingiram o mínimo de 500 intervalos. Sem amostra suficiente para o 0,1% low. Não há evidência de que os picos acima de 200 ms tenham sido eliminados. A referência de percurso validada continua sendo a 0.20.45.

#### Outras variantes preparadas

- **330, cópia em blocos**. A [rotina](android/managed/logic_block.h) mantém a última iteração e transfere em uma chamada síncrona o início das cópias de 256 bytes a 1.048.560 bytes. Somente na tarefa 0, em regiões legíveis e graváveis do port, sem sobreposição e sem enviar ponteiros para outras threads. O [teste nativo isolado](tools/test_scheduler_android.py) no Poco passou em 108 comparações locais, 28 casos do seletor anterior e no teste de textura. O ganho de FPS permanece desconhecido.
- **323, leitura vetorial**. A [variante](tools/mobile_scan.py) agrupa oito leituras de 16 bytes por iteração com uma barreira de aquisição. Exige de 32 a 65.536 elementos, intervalo legível e separado da pilha local. A lógica de comparação, os últimos elementos e os endereços fora das condições seguem o caminho anterior. As [4.200 comparações ARM64](tools/test_mobile_scan.py) verificaram registradores, pilha e buffers, incluindo sobreposição com a pilha, limites e recusa de acesso. Em uma busca sintética sem acerto, as instruções executadas passaram de 287 para 302 com 32 itens, de 608 para 524 com 128 e de 3.604 para 2.596 com 1.024. São contagens no emulador. Falta medir a distribuição de tamanhos e o custo no Poco.
- **Composição dos testes**. O [seletor](android/managed/logic_trial.c) inclui a combinação da 426 com a cópia de renderização da 610. Uma segunda combinação acrescenta a 330. A 323 permanece isolada. Os testes combinados verificam se cada rotina entrou nas seis janelas centrais. As variantes de partida retomam as otimizações 120 quadros após a comparação e desarmam a seleção ao perder as condições de cena, apresentação ou atividade.

#### Estado da compilação antes da reconexão

A compilação mais recente da 0.20.46 (código 109, SHA-256 `04bfd72472b187099c00785bb7ab448dc22264ebbac660b9f2756e81f571d405`) inclui o diagnóstico por quadro, o teste da 323 e as variantes combinadas. Foi compilada e assinada no PC. Os testes do PC validaram o vínculo da biblioteca, a identidade da assinatura, o DXVK, 100 sequências ARM64 de seleção e 71 testes Python de análise e coleta. A primeira desconexão USB adiou a instalação. Até a reconexão, o APK ativo era o do commit `fcb18dc`. O APK 04bfd724 foi instalado e conferido na retomada descrita acima. Os testes da 330 executados no Poco usaram um programa isolado.

#### Roteiro original para comparar as variantes

1. Conferir o aparelho com `adb devices -l`. Com a versão de teste fechada, usar `python tools/test_managed.py --install-only` para atualizar sem remover o pacote. Os APKs e as evidências locais ficam fora do repositório.
2. Usar `python tools/poco_split_run.py logicpair` para repetir a comparação recusada. Após abrir a partida Normal a 0% do Pântano Tinteiro em 720p, manter os controles em repouso até o resultado. A referência reúne 360 quadros iniciais e 360 finais, e o experimento usa os 720 centrais. Um processo por execução.
3. Avaliar separadamente `logicblockcost` e `logicscancost` com o mesmo script. Os modos com o sufixo `cost` medem CPU por tarefa, marcam quadros de pelo menos 130 ms e registram faltas de página e trocas de contexto do executor se disponíveis. Não usar esses modos para validar FPS. Para FPS, repetir como `logicblock` e `logicscan`.
4. Se os testes isolados justificarem a combinação, medir `logicduo` e depois `logictrio`. Para testar movimento após as comparações, os modos `logicduoplay` e `logictrioplay` emitem `PlayStart` e confirmam atividade a cada 120 quadros pelo log `OriJobs`. Descartar percursos com `LogicCancel`. Não agregar partidas com movimento e ensaios parados. A abertura pelo ícone mantém o comportamento anterior.

### 0.20.45 · Cópias da tarefa de renderização em 720p

#### O que mudou

A tarefa 11 faz milhares de cópias pequenas por quadro na rotina 610 do Unity. A [variante ARM64](tools/mobile_rcpc.py) preserva a seleção RCpc, os primeiros bytes, a última iteração de 128 bytes e a cauda. Só o miolo de cópias para a frente, sem sobreposição e de até 64 KiB, pode passar por `memcpy` síncrono com barreiras antes e depois. A execução permanece na tarefa que tem acesso aos dados. A abertura pelo ícone não ativa esse experimento.

A primeira compilação (`5adfd98d…694d`) exigia origem e destino na memória privada do port. No Poco, em 1.440 quadros no Pântano Tinteiro, 37.440 das 2.900.818 chamadas avaliadas tinham sobreposição. As outras 2.863.378 tinham destino externo. Nenhuma ativou a cópia otimizada. O analisador rejeitou a comparação de FPS.

A segunda compilação (`0.20.45`, código 108, SHA-256 `d6d8877ec3bdfb81ef57bde6391d08dcfb2179e80d5465e65522c769821beb2c`) preserva a assinatura e a biblioteca DXVK da 0.20.44. A [ponte D3D11](android/guest_dx.h) reconhece um `Map` bem-sucedido de buffer de escrita em modo descarte ou sem sobrescrita. As duas medidas de tamanho que o DXVK fornece devem coincidir. A [verificação](android/managed/prep_copy.h) exige que o destino inteiro caiba nessa faixa e que a origem esteja na memória legível do port. Uma chamada gráfica ou troca de tarefa revoga a faixa. Nenhum ponteiro mapeado vai para outra thread. A correção de `geometryStreams`, a vinculação de memória e os formatos de textura permanecem inalterados.

#### Como conferir

No PC, [2.668 comparações ARM64](tools/test_prep_copy.py) verificaram todos os bytes e o estado do processador emulado, incluindo 976 ativações. Mais 24 casos conferiram os dois lados do limite de 64 KiB. O teste cobre sobreposição, alinhamento, limites de mapeamento e recusa de leitura. O [controle do experimento](tools/test_logic_gate.py) passou em seis execuções de 1.440 quadros e 36 cancelamentos. Outras 960 comparações verificaram a cópia RCpc. O teste das rotinas 330 e 426 conferiu também o binário empacotado.

No Poco, executar `python tools/poco_split_run.py logic610cost` para diagnóstico e `python tools/poco_split_run.py logic610` para FPS. Usar a partida Normal a 0% no Pântano Tinteiro e manter o personagem parado. O [analisador](tools/poco_logic.py) compara 360 quadros de controle, 720 experimentais e mais 360 de controle. O modo de FPS desliga os contadores de volume e os relógios por tarefa. Conserva um indicador de ativação por janela, os registros normais do port e a coleta do SurfaceFlinger.

#### CPU no Poco

Uma execução terminou em segundo plano no quadro 7.527. O Android registrou `LOW_MEMORY` antes da ativação prevista no quadro 7.561. O teste completo usou outro processo desde o início da partida, sem misturar janelas. A opção `--attach-pid` permite acompanhar uma retomada com os mesmos parâmetros. O log do processo 22800 continha as cinco linhas finais de CPU após `LogicEnd` no quadro 8.400. Elas foram recuperadas do logcat. O coletor agora espera o `WorkerEnd` correspondente. A reprodução da coleta confirmou todas as métricas.

| CPU por quadro | Antes | Cópia em blocos | Depois | Controles reunidos |
|---|---:|---:|---:|---:|
| Tarefa 11, renderização | 25,88 ms | 15,99 ms | 25,80 ms | 25,84 ms |
| Tarefa 0, lógica | 49,60 ms | 49,73 ms | 49,50 ms | 49,55 ms |
| Thread do executor | 75,76 ms | 66,01 ms | 75,58 ms | 75,67 ms |

A tarefa 11 economizou 9,85 ms por quadro (38,11%). Nos 720 quadros de teste foram avaliadas 1.448.867 chamadas. As 18.720 com sobreposição continuaram no caminho original. As outras 1.430.147 usaram a faixa de escrita de buffers mapeados. O miolo copiado somou 2.427.125.376 bytes. A política 7 marcou 2,10 GHz nas amostras das 12 janelas. Isso não identifica o núcleo de cada tarefa. A bateria ficou entre 39,8 e 39,9 °C, estado térmico 0.

#### Vale distribuir essas cópias entre oito threads?

Com o aplicativo fechado, `python tools/poco_prep_batch.py CAMINHO_DO_DIAGNOSTICO_JSON --device` executa [lotes sintéticos](tools/test_prep_batch.c) de dimensões derivadas da média do diagnóstico. Nesta medição, cada lote teve 1.986 cópias de tamanhos aproximadamente iguais, somando 3.371.008 bytes em memória privada. A variante agrupada fez uma cópia contígua por subdivisão do lote. O teste alternou a ordem dos limites e verificou os dados e as bordas de cada buffer. Cada valor abaixo é a mediana de 24 tentativas, em milissegundos.

| Limite de threads | Separadas, rodada 1 | Separadas, rodada 2 | Agrupadas, rodada 1 | Agrupadas, rodada 2 |
|---:|---:|---:|---:|---:|
| 1 | 0,681 | 0,583 | 0,527 | 0,491 |
| 2 | 1,866 | 0,992 | 1,421 | 0,811 |
| 4 | 1,588 | 1,336 | 1,288 | 1,280 |
| 8 | 1,570 | 1,309 | 1,629 | 1,025 |

O limite de oito resultou em até cinco participantes com trabalho. Uma thread terminou primeiro nas duas rodadas. O teste não reproduz a disposição real da memória do driver. A implantação preserva a ordem das cópias de cada buffer e evita distribuir ponteiros mapeados entre threads.

#### FPS exibidos pelo Android

Duas execuções separadas do diagnóstico, com o mesmo APK e o personagem parado. O SurfaceFlinger mede os intervalos de apresentação da superfície do jogo. Cada trecho começa e termina em marcações internas da cena. A referência combina o tempo e os intervalos dos controles anterior e posterior. O agrupamento das duas execuções também soma tempos e contagens, sem incluir os intervalos entre trechos.

| Ensaio | Intervalos | Duração | FPS | Média | P95 | P99 | 1% low |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 · controle | 641 | 52,24 s | 12,270 | 81,50 ms | 107,80 ms | 124,52 ms | 6,802 |
| 1 · blocos | 646 | 48,36 s | 13,357 | 74,87 ms | 97,53 ms | 124,52 ms | 5,476 |
| 2 · controle | 574 | 48,33 s | 11,876 | 84,20 ms | 107,96 ms | 132,85 ms | 6,689 |
| 2 · blocos | 660 | 48,41 s | 13,635 | 73,34 ms | 83,07 ms | 99,60 ms | 7,735 |
| Controles reunidos | 1.215 | 100,57 s | 12,081 | 82,78 ms | 107,93 ms | 132,83 ms | 6,721 |
| Blocos reunidos | 1.306 | 96,77 s | 13,496 | 74,10 ms | 91,31 ms | 116,24 ms | 6,270 |

Na primeira execução, os controles foram de 12,881 e 11,748 FPS. A política 7 variou de 2,10 a 1,90 GHz. Na segunda, os controles foram de 11,699 e 12,054 FPS. A política 7 ficou em 1,90 GHz nas 12 janelas. Nessa condição, a CPU do executor passou de 82,04 para 72,00 ms por quadro. As frequências medianas das políticas 0, 4 e 7 foram 1,30/1,90/1,90 GHz e 0,48/1,90/1,90 GHz, respectivamente. RSS mediano de 2.114 e 2.134 MiB. A bateria ficou entre 40,1 e 40,8 °C na primeira execução e 41,7 e 42,0 °C na segunda. Estado térmico 0 em ambas. Não houve medição de tempo ou frequência da GPU.

**O ganho médio de 11,71% em repouso ainda deixa o jogo longe dos 30 FPS.** Todos os intervalos ultrapassaram 33,33 ms. No modo experimental, três passaram de 200 ms (207, 257 e 282 ms), contra zero nos controles. Os dados não identificam a causa desses picos. O 1% low combinado piorou apesar do P95 e do P99 melhores. A amostra é insuficiente para o 0,1% low. A opção permanece desligada por padrão até investigar os picos e validar a via rápida em movimento.

#### Movimento com a configuração padrão

Depois do encerramento automático da comparação no quadro 8.280, a rotina original voltou a atender a tarefa 11. No mesmo processo, entre os quadros 8.615 e 9.371, quatro ciclos de salto, direita, salto e esquerda somaram 16 entradas. Foram 755 intervalos em 64,70 s, média de **11,669 FPS**, 85,70 ms por quadro, P95 de 107,98 ms e 1% low de 5,021 FPS. A bateria ficou a 41,7 °C, estado térmico 0. O personagem estava visível na plataforma ao final. Capturas posteriores ao percurso confirmaram um salto e a aterrissagem. O teste não mede movimento com a via rápida ativa.

### 0.20.44 · Separação experimental dos comandos de renderização

**A 0.20.44 original não enviou lotes à auxiliar. Uma variante conseguiu transferir um lote por quadro e caiu de 11,903 para 11,491 FPS (−3,46%) em 720p.** Os testes de FPS usaram o mesmo save com o personagem parado. A abertura pelo ícone mantém o executor anterior. O APK ARM64 original tem código de versão 107 e SHA-256 `7d6cb63b5780e91bb74b936144b0e11d021a86ed766bceb52bb04ad35a340c5f`. A assinatura e o SHA-256 da biblioteca gráfica conferem com a 0.20.43. A cópia de recuperação da versão anterior foi verificada antes da alteração.

#### O que pode rodar em paralelo

Na 0.20.42, a tarefa 0 ainda consumia 55,55 ms de CPU depois de sinalizar a 11. No sentido inverso sobravam 0,22 ms. A [nova transferência](android/workers.h) começa quando a 0 publica um evento ou semáforo pelo qual a 11 já espera. A tarefa 11 consome o sinal normalmente. Uma vez por quadro, a 0 pode retomar enquanto a thread nativa `OriRender11` envia um lote já preparado. O Android escolhe os núcleos. O código não fixa afinidade.

O [executor](android/managed/split.c) alterna entre dois lotes de até 64 comandos. Na versão original, a retomada antecipada no primeiro lote requer 16 comandos e pelo menos um desenho. A tarefa 11 pode preparar o lote seguinte enquanto a auxiliar envia o anterior. Apenas uma thread de cada vez usa o contexto gráfico. O restante da tarefa 11, a execução Win64, a pilha, o estado de CPU, os eventos e as tabelas de objetos ainda compartilham a thread original. O teste não representa paralelismo integral das duas tarefas.

A [ponte](android/guest_dx.h) admite 24 métodos sem valor de retorno em cada um dos dois tipos de contexto. Copia os argumentos e as listas de até 16 referências traduzidas, incluindo passos e deslocamentos dos buffers de vértices. A fila termina antes de Map, Unmap, Present, alterações de referência, comandos não habilitados e uso do contexto por outra tarefa. O encerramento aguarda a auxiliar antes de liberar objetos. Permanecem intactos os caminhos do Mali para `geometryStreams`, vinculação de memória, DXVK e armazenamento do perfil.

#### Validação disponível

- No Windows, o [teste com duas threads](tools/test_split_android.py) usa o escalonador do port, fibras do Windows no lugar da troca de pilhas ARM64 e chamadas gráficas simuladas. Conferiu 48 assinaturas, 720 retomadas e 58.320 comandos. Verificou ordem dos argumentos e dos comandos, estado local, erros, cancelamento e encerramento com trabalho pendente.
- Durante uma carga artificial de 250 ms, a execução registrada amostrou as CPUs lógicas 4 e 6. O tempo de CPU somado excedeu o intervalo decorrido em cerca de 234 ms. A resolução do relógio do Windows limita a precisão. Essa verificação não executa o jogo, o driver Mali ou o DXVK.
- O executável de teste para Android passou no Poco com a troca de pilhas ARM64 real. Os testes no PC cobriram também 52 verificações da família `test_poco*.py`, 28 sequências do seletor anterior e os 3.072 casos ARM64 das rotinas 330 e 426. Para reproduzir o teste no Windows, executar `python tools/test_split_android.py --host CAMINHO_DO_ZIG` com Zig 0.13.0 e os arquivos de interface já gerados.

#### Testes no Poco em 16/12/2026

O APK do commit `f256072` e a variante de lote curto têm código de versão 107. O SHA-256 do APK original começa por `7d6cb63b` e o da variante é `7b1e406632a62a1541a28cc446bf3c1a19d127737bd6c41f765e0e3ea08a630f`. Mesma assinatura e mesma biblioteca DXVK. Entre os arquivos internos dos APKs, só `libboot.so` mudou.

**O teste isolado passou, mas o APK original não enviou nenhum lote durante a partida.** Nas duas execuções de 720 quadros experimentais, a tarefa 0 sinalizou a 11 em todos os quadros. A primeira execução, com relógios de CPU, registrou 7.772.616 comandos processados na thread original e uma entrada no controle final. Foi descartada para FPS. A segunda, sem os relógios, teve 7.615.734 comandos locais e entrada estável. O controle de inatividade do [analisador](tools/poco_split.py) permitiu medir o custo dessa tentativa. A auxiliar não executou nenhum comando.

Para isolar o mínimo de 16 comandos, a opção de compilação `--split-first-draw` libera o primeiro lote assim que ele contiver um desenho elegível. As barreiras de acesso aos recursos continuam nos mesmos lugares. Na configuração de teste, um lote com dois comandos seguido de uma página cheia e uma cauda curta reproduziu a falha de transferência sob o limite antigo. Com o limite novo, o teste passou no Windows e no Poco. Em cada ensaio ARM64 isolado foram conferidas 48 assinaturas, 720 transferências e 58.320 comandos simulados.

**FPS exibidos em 1280 × 720, no Pântano Tinteiro com Ori parado.** O trecho de referência reúne apenas intervalos válidos dos dois controles, sem incluir o tempo entre eles. A coluna de variação usa a referência da própria execução. A duração inclui apenas os intervalos usados para as médias de cada condição. Os 720 quadros experimentais e 720 de controle são contagens internas. A coleta exclui intervalos fora dos limites definidos pelos registros periódicos do jogo.

| Execução | Antes | Depois | Referência | Teste | Diferença | Lotes na auxiliar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original, mínimo de 16 | 11,354 | 11,488 | 11,426 | 11,417 | −0,009 | 0 |
| Primeiro desenho, sem lote na auxiliar | 11,667 | 11,711 | 11,689 | 11,437 | −0,252 | 0 |
| Lógica pronta no desenho | 12,034 | 11,772 | 11,903 | 11,491 | −0,412 | 720 |

| Execução | Intervalos | Segundos | Média em ms | P95 em ms | 1% low em FPS | CPU do executor em ms/quadro |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original, referência | 597 | 52,25 | 87,519 | 116,204 | 5,601 | 84,909 |
| Original, tentativa sem transferência | 690 | 60,43 | 87,586 | 116,214 | 5,548 | 84,926 |
| Primeiro desenho, referência | 566 | 48,42 | 85,552 | 108,019 | 7,376 | 83,921 |
| Primeiro desenho, tentativa sem transferência | 693 | 60,59 | 87,434 | 108,115 | 6,388 | 85,462 |
| Lógica pronta, referência | 574 | 48,22 | 84,012 | 108,078 | 6,454 | 81,716 |
| Lógica pronta, lotes transferidos | 695 | 60,48 | 87,027 | 110,595 | 4,791 | 84,392 |

A primeira variante também deixou a auxiliar ociosa. Os 720 sinais e as 7.619.298 chamadas locais mostram que diminuir o lote, por si só, não basta. A tentativa ficou 0,252 FPS abaixo da referência nessa sessão.

Na segunda variante, `--split-ready` mantém o lote curto e verifica no instante do desenho se a tarefa 0 pode continuar. O sinal inicial perde validade em uma troca de tarefa ou na apresentação de um quadro. A verificação aceita uma tarefa executável ou um evento já sinalizado. Não consome o evento, não ignora a espera de um mutex e nunca executa a CPU Win64 em duas threads. A fila continua sendo esvaziada nas mesmas barreiras. Há no máximo uma retomada antecipada por quadro. O contador `late` registra retomadas fora do sinal inicial. O contador `event` registra o subconjunto dessas retomadas que encontrou um evento disponível.

Para repetir, usar `ORI_COVERAGE=1` com `python tools/apk.py --managed --mobile --profiled --probe-present` e adicionar somente a opção da variante escolhida. Os testes isolados aceitam `--first-draw` ou `--ready` junto de `--device`. O comando para medir FPS é `python tools/poco_split_run.py split`. Se não houver transferência, a análise principal recusa o resultado. Para verificar somente o custo da tentativa, executar `python tools/poco_split.py PREFIXO PID --idle-control`. Essa opção rejeita amostras com envio de lotes ou mudança de entrada.

O limite de 0,1% low exige mais intervalos do que há em cada condição. Não há medição direta de duração de GPU. As amostras de frequência descrevem a política de CPU e não identificam em qual núcleo cada thread estava. As amostras de temperatura são da bateria.

**Resultado da segunda variante.** O SHA-256 do APK com `--split-ready` é `597118a89d1f7556557cd92d95f0abc0fb7ffdc63a4fb7443c8477d6868d2fb6`. A auxiliar recebeu 720 lotes com 2.160 comandos, incluindo 720 desenhos. As 720 retomadas ocorreram após o sinal inicial perder a validade ou não ser acionado, quando a tarefa 0 aguardava um evento já disponível. Não foi preciso direcionar a execução da tarefa 0 para a 11 no começo da fatia. Dos 7.615.850 comandos registrados pelo mecanismo de lotes, só 0,028% foram para a auxiliar. Essa fração conta comandos, sem estimar o custo de cada um.

Na medição com transferências, houve imagem antes e depois e amostras com cor durante todo o teste. O contador de entradas permaneceu em 4. O intervalo médio aumentou 3,015 ms e a CPU da thread do executor aumentou 2,676 ms por quadro. A taxa caiu em relação a ambos os controles e o 1% low piorou. A comparação mede em conjunto a preparação dos lotes, a ordem de execução e a transferência de trabalho. Uma sessão não permite atribuir a queda exclusivamente ao escalonador do Android ou a uma dessas etapas. Nenhum dos três experimentos deve ser ativado por padrão.

O Android registrou estado térmico 0 em todas as amostras usadas nas comparações. Os intervalos de temperatura nas três execuções foram 42,5–42,8 °C, 43,0–43,2 °C e 41,7–41,8 °C. As amostras de frequência da política 7 permaneceram em 1,8, 1,8 e 1,9 GHz, respectivamente. As medianas de memória residente foram 2.110, 2.109 e 2.102 MiB. Comparar sempre dentro da mesma execução. A última medição com movimento continua sendo a da 0.20.43.

Os registros locais ficam em `build/managed/device-runs/`. Os prefixos `foreground-244-13298-20261216-001027-` e `foreground-244-6486-20261216-002238-` usam o sufixo `idle-conditions.json`. O prefixo `foreground-244-20981-20261216-003925-` usa `conditions.json`. O relatório local `poco-0.20.44-720p.html` reúne os gráficos das três sessões.

#### Tempo de CPU com a auxiliar ativa

O diagnóstico separado, PID 25235, repetiu 720 retomadas com 720 lotes e 2.160 comandos. Com os relógios ativos, o envio dos lotes consumiu 10,283 ms de CPU na auxiliar durante o trecho experimental inteiro, em média **0,0143 ms por quadro**. O intervalo medido ao aguardar a auxiliar foi de 0,00136 ms por quadro. Esse tempo de espera não inclui o custo de captura, cópia dos argumentos ou troca de tarefas.

Em 650 das 720 retomadas as leituras iniciais de CPU das duas threads apontaram núcleos diferentes. O limite inferior de CPU simultânea ficou em zero. As leituras podem ocorrer em instantes diferentes, e um trabalho tão curto pode não ser distinguível pelo método. Não há evidência de sobreposição sustentada. A temperatura da bateria variou de 43,2 a 43,4 °C com estado térmico 0. O arquivo local é `build/managed/device-runs/foreground-244-25235-20261216-004943-conditions.json`. Essa execução não entra nos números de FPS.

**Decisão.** Manter o executor anterior ao abrir pelo ícone. Com 84,01 ms por quadro na referência, faltam cerca de 50,68 ms para chegar a 33,33 ms. Vale medir o tempo acumulado por quadro em operações maiores e independentes antes de mudar de novo o escalonador. Uma candidata é a preparação dos dados de renderização antes do envio ao DXVK. O perfil da 0.20.43 mostrou atividade de cópias nessa fase. Ainda é necessário verificar dependências e medir o tempo recuperável.

#### Protocolo de teste no Poco

Com o jogo fechado, executar primeiro `python tools/test_split_android.py --device`. Conferir o APK com `python tools/test_managed.py --check` e atualizar com `python tools/test_managed.py --install-only`, preservando os dados. Cada linha abaixo é uma execução separada de `python tools/poco_split_run.py MODO`. Abrir o mesmo save Normal a 0% e manter Ori parado no Pântano Tinteiro.

| Modo | O que muda nas seis janelas centrais | Pergunta |
|---|---|---|
| `splitcost` | Lotes na auxiliar, com relógios de CPU e amostras de núcleo | Há trabalho simultâneo verificável com a tarefa 0? |
| `splitorder` | Mesma troca antecipada e formação dos lotes, execução na thread original | Quanto custa mudar a ordem e preparar lotes? |
| `split` | Lotes na auxiliar, sem o perfil de CPU | Os intervalos apresentados melhoram contra os dois controles? |

O teste começa após RCpc, com imagem recente e a tarefa 11 apresentando na cena 299. Cada sessão compara 360 quadros de referência, 720 experimentais e 360 de referência. A [coleta](tools/poco_split_run.py) filtra os logs pelo PID, aguarda o fim e grava o relatório local. O [analisador](tools/poco_split.py) rejeita execução interrompida, troca de cena, entrada alterada, falta de retomadas e trechos sem imagem. Com contadores ativos ele não publica FPS. Sem contadores usa os intervalos apresentados pelo SurfaceFlinger.

Para estimar simultaneidade, somar o tempo de CPU de cada par medido e subtrair o intervalo entre o primeiro início e o último fim. Somar apenas excessos positivos. Esse limite inferior é conservador dentro da precisão dos relógios. Um valor zero é inconclusivo. Leituras de núcleos diferentes, por si sós, não garantem simultaneidade. Exigir uma repetição com ganho em FPS e nova verificação de movimento, salto, aterrissagem, imagem e transição antes de mudar o padrão.

Evidências locais em `build/managed/apk-0.20.44-pc.json`, `build/boot/build244.log`, `build/boot/split244-windows.log` e `build/boot/poco244-tests.log`.

### 0.20.43 · Duas rotinas da tarefa principal em 720p

**Estado em 15/12/2026** · APK ARM64 compilado, assinado e verificado no Poco. As rotinas 330 e 426 completaram os diagnósticos de CPU e os testes de FPS em 720p. Nenhuma demonstrou ganho de FPS. Após o ensaio da 330, a partida parada sem contadores de tarefas registrou 11,58 FPS. O APK local da 0.20.43 tem SHA-256 `4f4ad7ad51c959a84f1a57b7988555d4ed0debab1fbdee7369e3e498e15a27f8`. O hash do DXVK coincide com o da 0.20.42, cuja cópia de recuperação também foi verificada.

O diagnóstico da 0.20.42 atribuiu 55,566 ms de CPU por quadro à tarefa 0 e 28,908 ms à 11 no mesmo executor. Mesmo com sobreposição perfeita e sem outros custos, a principal teria de economizar **pelo menos 22,23 ms** para caber em 33,33 ms. No perfil da 0.20.43 após RCpc, as quatro funções mais frequentes reuniram 38,64% das amostras da tarefa 0. A função da 330 liderou a lista, e mais da metade de suas amostras ocorreu fora do trecho modificado.

#### O que mudou

O [gerador](tools/mobile_logic.py) confere hashes das entradas e os símbolos exportados. Ele escolhe uma versão do laço pelo alinhamento da origem e do destino. Os incrementos preservam o alinhamento durante a iteração. A ordem das operações de memória, inclusive quando há sobreposição, continua a mesma.

- Unidade 426, `F_160b0b6b0`, 262 amostras. Lê quatro bytes a cada 16 bytes e grava os valores em sequência. Trata grupos de quatro e os últimos um a três itens. Duas comparações com sinal foram simplificadas. A compilação confere as instruções do caminho original e do chamador. O teste confere as quatro chamadas internas.
- Unidade 330, `F_1608c3ca0`, 385 amostras na função inteira. A alteração é local ao laço de 16 bytes. A média anterior de 147,35 bytes por chamada e a ausência de lotes de 512 KiB na 0.20.41 motivaram reduzir o trabalho dentro do laço. Os dados permanecem no executor atual.

O [controle de cada ensaio](android/managed/logic_trial.c) ativa uma única alternativa, exclusivamente durante a execução da tarefa 0. A abertura pelo ícone usa as rotinas de referência. As opções de diagnóstico contam chamadas, itens, chamadas de um a três itens e execuções da alternativa. No ensaio de FPS, esses contadores ficam desligados.

#### Comparação no PC

Foram 1.152 casos da 330 e 1.920 da 426. Em cada caso o [teste ARM64](tools/test_mobile_logic.py) comparou cinco configurações com os objetos de referência da 0.20.42 e um cálculo independente dos bytes esperados. Conferiu também os registradores vivos na saída do laço 330, o estado e a pilha da rotina 426 e, em 144 casos, a sequência de acessos e as barreiras. Os três modos sem contadores da rotina sob teste coincidiram com o código da biblioteca empacotada. O [teste de controle](tools/test_logic_gate.py) completou quatro sequências e confirmou 24 cancelamentos simulados.

Contagem de instruções executadas no emulador, com endereços alinhados. Inclui a seleção da rotina na 0.20.43. Na 330 cobre apenas o trecho entre a decisão de usar o laço local e a próxima leitura do jogo. Na 426 cobre a função inteira.

| Unidade | Itens | 0.20.42 | 0.20.43 referência | 0.20.43 experimento |
|---|---:|---:|---:|---:|
| 426 | 1 | 56 | 61 | 52 |
| 426 | 3 | 72 | 77 | 64 |
| 426 | 9 | 121 | 126 | 100 |
| 426 | 64 | 471 | 476 | 339 |
| 330 | 1 | 16 | 20 | 19 |
| 330 | 2 | 28 | 32 | 29 |
| 330 | 9 | 112 | 116 | 99 |
| 330 | 64 | 772 | 776 | 649 |

A primeira versão do seletor acrescentava nove instruções à referência da 330 e oito à da 426. Preparar a decisão na troca de tarefa reduziu o custo a quatro e cinco, respectivamente. Ainda há regressão de contagem para um e dois itens alinhados na 330 frente à 0.20.42. A contagem de instruções não mede ciclos, esperas de memória ou FPS. A comparação dentro da 0.20.43 inclui o seletor nos dois caminhos. Antes de promover qualquer mudança, comparar a versão sem instrumentação com a 0.20.42 nas mesmas condições.

Para reproduzir no PC com as entradas locais já preparadas, usar `python tools/apk.py --managed --mobile --profiled --probe-present`, `python tools/test_managed.py --check`, `python tools/test_mobile_logic.py --linked`, `python tools/test_logic_gate.py` e `python tools/test_poco_logic.py`.

#### Por que a rotina 330 continua desligada

**A 330 não melhorou os FPS em 720p.** O PID 26892 mediu a lógica principal. O PID 8021 mediu a apresentação em outro processo, sem o temporizador das tarefas, a amostragem de CPU, os contadores por chamada e as inspeções gráficas. Ambos usaram o APK de `ef7fea9` e o save Normal a 0% no Pântano Tinteiro. Durante a comparação não houve toques nem capturas manuais de tela. A cena 299, os quatro comandos acumulados e os 6.626.725 blocos BC7 ficaram estáveis.

No diagnóstico, o tempo médio da tarefa 0 caiu de 54,058 para 53,048 ms nos 1.440 quadros após o quadro 7.200. A frequência caiu nas janelas de controle finais. As três primeiras janelas da referência e as seis da alternativa tinham leituras da política 7 a 1,9 GHz. Nesse recorte, o tempo passou de **53,156 para 53,048 ms**, uma economia de 0,109 ms ou 0,20%. O desvio padrão das três referências foi 0,706 ms. A comparação com os 55,566 ms da 0.20.42 mistura frequências e instrumentos diferentes.

Das 15.903.658 chamadas da alternativa, 15.211.417 (95,65%) processaram de um a três itens. A média de 147,35 bytes por chamada é influenciada pela minoria de cópias maiores. A contagem disponível não separa os tamanhos de um, dois e três itens.

No teste de tela, o log registrou `details=0`, as doze janelas mantiveram os contadores zerados e o log OriPerf ficou vazio. O Android forneceu os instantes de apresentação da SurfaceView. O aplicativo manteve os registros normais de progresso e apresentação. Os 1.440 quadros foram divididos em 360 de referência, 720 com a alternativa e 360 de referência. O analisador descarta os intervalos de fronteira. Os dois controles foram reunidos a partir dos intervalos individuais, sem incluir a pausa entre eles.

| Trecho da 0.20.43 a 1280 × 720 | Intervalos | Duração | FPS | 1% low | Média | p95 |
|---|---:|---:|---:|---:|---:|---:|
| Referência antes da 330 | 328 | 28,17 s | 11,645 | — | 85,87 ms | 107,96 ms |
| 330 ativa | 656 | 56,53 s | 11,604 | 6,20 | 86,18 ms | 107,96 ms |
| Referência depois da 330 | 327 | 28,25 s | 11,575 | — | 86,39 ms | 107,96 ms |
| Referência combinada | 655 | 56,42 s | 11,610 | 5,94 | 86,13 ms | 107,96 ms |
| Partida parada após o ensaio | 701 | 60,52 s | 11,583 | 6,79 | 86,33 ms | 107,98 ms |
| Movimento e saltos após o ensaio | 779 | 68,69 s | 11,341 | 4,48 | 88,17 ms | 108,02 ms |

Todas as janelas da comparação de FPS tinham amostras da política 7 a 1,8 GHz. A temperatura da bateria variou de 42,8 a 43,1 °C e o estado térmico do Android foi 0. O tempo de CPU da thread do Unity caiu de 84,161 para 83,582 ms por quadro. A diferença de −0,006 FPS ficou entre as variações dos próprios controles. A diferença do 1% low envolve apenas sete intervalos lentos por condição. Nenhum trecho teve 5.000 intervalos para estimar o 0,1% low pelo critério usado.

**Partida após a comparação** · A alternativa desligou no quadro 8.640. Entre 8.723 e 9.425, Ori ficou parado. Entre 9.614 e 10.394, repeti quatro vezes salto, direita, salto e esquerda, com 240 ms por salto, 670 ms por direção e pausas de 3 s. O contador passou de 4 a 20 e Ori ficou visível sobre a plataforma no fim. Todos os 779 intervalos excederam 33,33 ms. O p99 foi 159,55 ms e o pior intervalo foi 365,30 ms. Um recorte mais curto dos mesmos 16 comandos mediu 11,333 FPS. Esse percurso cobre um trecho curto da partida.

Durante o percurso, em 600 quadros completos, a thread do Unity usou 85,02 ms de CPU por quadro e o tempo decorrido em Present foi 0,122 ms. O RSS mediano foi 2.184 MiB. As políticas de CPU 0, 4 e 7 tiveram medianas de 0,48, 1,8 e 1,8 GHz. A bateria ficou em 43,3 °C, estado térmico 0. A frequência e o tempo de GPU por quadro não foram medidos. O tempo em Present não representa toda a renderização.

Evidências locais em `build/managed/device-runs/`, prefixos `foreground-243-26892-` e `foreground-243-8021-`. Conferir `conditions.json`, `OriJobs.log`, `OriPerf.log`, `OriNative.log`, `OriTextures.log`, `sf.jsonl` e, no PID 8021, `idle-full.json`, `route-full.json`, `matched-input-full.json` e `after-route.png`.

#### Resultado no Poco · rotina 426 com contadores

**Ainda não há redução comprovada frente aos 55,57 ms da 0.20.42.** A 0.20.43 do commit `ef7fea9` foi instalada por cima da 0.20.42 e o SHA-256 do APK no aparelho foi confirmado. No ensaio `logic426cost` o PID foi 18948, a thread Android do Unity foi 31984 e a tarefa de apresentação tinha o identificador 31995. O save Normal a 0% abriu em 1280 × 720. Ori ficou visível sobre a plataforma antes e depois. A cena 299, os 6.626.725 blocos BC7 e os quatro comandos acumulados ficaram constantes.

A comparação começou após o quadro 7.440 e terminou no 8.880. A tarefa 0 consumiu 61,347 ms por quadro nas três primeiras janelas de controle e 61,077 ms nas três últimas. Nas seis janelas centrais houve duas com frequências mais altas. A CPU da tarefa 11 também caiu para 29,67 e 28,12 ms nessas duas janelas, embora a mudança estivesse restrita à tarefa 0.

| Amostras de frequência da política 7 | Referência 0.20.43 | Alternativa 426 | Diferença |
|---|---:|---:|---:|
| Todas as 12 janelas | 61,212 ms | 58,815 ms | 2,396 ms |
| 1,6 GHz em 6 janelas de controle e 4 da alternativa | 61,212 ms | 60,501 ms | 0,711 ms (1,16%) |
| 1,8 GHz em 2 janelas da alternativa | Sem controle | 55,445 ms | Indeterminada |

O desvio padrão entre as seis janelas de controle foi 0,80 ms. Os 0,71 ms são um indício de ganho pequeno em uma única execução. As duas janelas históricas de controle da 0.20.42 tinham amostras a 1,8 GHz e custaram 55,791 e 55,340 ms. A diferença entre a média histórica e os 55,445 ms das duas janelas a 1,8 GHz da 0.20.43 foi 0,121 ms. As compilações, os contadores e as condições térmicas diferiam. O valor foi calculado antes do arredondamento.

Para reproduzir, usar `python tools/poco_logic.py PREFIXO PID --conditions`. O relatório mostra a comparação completa e agrupa janelas de 120 quadros com pelo menos dois registros Live distintos e a mesma frequência amostrada na política 7. A frequência de cada consulta é associada ao último Live observado. A amostragem não identifica o núcleo que executou a tarefa nem garante frequência constante entre consultas. A bateria ficou entre 44,7 e 44,8 °C no recorte. O SurfaceFlinger confirmou 133,58 s entre os limites internos. A medição com contadores serve para diagnóstico de CPU.

**Achado para o próximo experimento** · As 26.145.088 chamadas com contagem positiva estavam todas na faixa de um a três itens. A soma de 78.435.264 itens equivale exatamente ao limite superior dessa faixa. Cada chamada processou três itens, cerca de 18.156 chamadas por quadro. Antes de mudar a lógica, vale medir o custo de preparar e restaurar o estado de cada chamada curta. Uma especialização deve preservar acessos sobrepostos, barreiras, estado e ordem das operações.

#### Resultado no Poco · rotina 426 sem contadores

**A 426 ficou entre os dois controles.** A diferença para a referência combinada foi de +0,002 FPS. Os controles diferiram entre si em 0,454 FPS. As alternativas 426 e 330 continuam desligadas por padrão.

| Pântano Tinteiro, 720p | Intervalos | Duração | FPS | 1% low | Média | p95 |
|---|---:|---:|---:|---:|---:|---:|
| Controle inicial | 313 | 28,30 s | 11,060 | — | 90,41 ms | 132,86 ms |
| 426 ligada | 656 | 60,63 s | 10,821 | 3,62 | 92,42 ms | 149,42 ms |
| Controle final | 341 | 32,15 s | 10,606 | — | 94,29 ms | 141,11 ms |
| Controles reunidos | 654 | 60,45 s | 10,819 | 4,22 | 92,43 ms | 141,09 ms |

Usei o mesmo APK `ef7fea9`, PID 19864, thread Android 25661, em `logic426`. No carregamento houve uma tela preta temporária e esperas das tarefas 0 e 11 entre os quadros 5.482 e 5.484. Ori apareceu na plataforma antes do ensaio. O RCpc entrou no quadro 6.001. Entre os limites 6.120 e 7.560, os registros confirmaram 12 janelas de 120 quadros, `details=0`, cena 299, 6.626.725 blocos BC7 e seis comandos acumulados sem alteração. Nenhuma amostra de superfície estava preta no ensaio. O log de perfil ficou vazio. Ao fim, a 426 desligou e Ori continuava visível.

O [analisador](tools/poco_logic.py) usou os intervalos do SurfaceFlinger dentro de cada condição. As bordas das trocas ficaram de fora. A referência combina os dois conjuntos de intervalos, sem contar o tempo entre eles. Todos os intervalos ultrapassaram 33,33 ms. Os sete piores de cada condição definem o 1% low. Não há 5.000 intervalos por condição para o 0,1% low.

A thread Android do Unity consumiu 85,390 ms de CPU por quadro nos controles e 84,680 ms com a 426. A política 7 teve amostras de 1,8 e 1,9 GHz. A 1,8 GHz ficaram três janelas do controle final e duas da 426, com 86,643 e 84,587 ms de CPU. A 1,9 GHz ficaram quatro janelas da 426 sem controle equivalente. As três janelas iniciais misturaram frequências. Esses tempos incluem as outras tarefas no mesmo executor e não permitem isolar o custo da tarefa 0 ou confirmar redução frente aos 55,57 ms históricos.

**Variação entre quadros** · Na janela que termina no quadro 7.080, o tempo decorrido chegou a 120,38 ms por quadro e o de CPU a 93,47 ms. A thread pode passar parte desse intervalo pronta para executar, aguardando CPU. O contador do escalonador registrou 6,47 s de espera em fila no recorte de cerca de 129 s da sessão. Essa medida é agregada e não atribui uma causa a cada atraso. Mesmo eliminando toda essa espera, o custo de CPU excederia o orçamento de 33,33 ms. O tempo em Present foi de 0,255 ms em média nas 12 janelas. O tempo e a frequência de GPU não foram medidos.

A bateria variou de 41,2 a 42,0 °C, com estado térmico 0. O RSS mediano foi 2.104 MiB. As políticas 0, 4 e 7 tiveram medianas de 1,3, 1,8 e 1,9 GHz. As medições da 330 e da 426 foram feitas em sessões diferentes. Cada comparação usa os seus próprios controles.

Evidências locais em `build/managed/device-runs/` com prefixo `foreground-243-19864-`. Conferir `conditions.json`, `OriJobs.log`, `OriPerf.log`, `OriNative.log`, `OriTextures.log`, `sf.jsonl`, `transition.txt`, `fps.html` e `binary-check.json`.

#### Perfil de CPU após RCpc · 0.20.43

**O laço modificado na 330 cobre só uma parte do trabalho da função.** A função inteira liderou a tarefa 0 nas duas metades do perfil. Das 558 amostras dessa função, 235 caíram no trecho do teste de cópia da 330 e 323 fora dele. A faixa de instruções de `+0x1338` até antes de `+0x1640`, definida para a 0.20.43 no [teste ARM64](tools/test_mobile_logic.py), representou **5,56% das amostras da tarefa 0**. A porcentagem mede a presença das instruções nas amostras. Ela não indica a economia possível de tempo.

| Função na tarefa 0 | Primeiros 360 quadros | Últimos 360 quadros | Total | Fração da tarefa |
|---|---:|---:|---:|---:|
| `F_1608c3ca0` · função da 330 | 271 | 287 | 558 | 13,21% |
| `ori_logic_original` · versão de referência da 426 | 171 | 211 | 382 | 9,04% |
| `F_160896510` | 195 | 168 | 363 | 8,59% |
| `F_160b0fb50` · chamador da 426 | 153 | 176 | 329 | 7,79% |
| Todas as funções da tarefa 0 | 2.134 | 2.090 | 4.224 | 100% |

As quatro funções somaram 38,64% das amostras da tarefa 0. A 426 original e seu chamador somaram 16,83%. Na tarefa 11, `ori_rcpc_copy` concentrou 698 de 2.107 amostras (33,13%), com 345 na primeira metade e 353 na segunda. As demais tarefas somaram 27 amostras. Esses números descrevem apenas a thread observada. Chamadores também podem fazer outros trabalhos. Uma amostra próxima de uma instrução não prova que ela causou o atraso.

**Próximo experimento** · Medir no chamador quantas das quatro chamadas à 426 processam três itens e quais dados são relidos ou salvos entre elas. Verificar se o mesmo caso se repete por quadro antes de agrupar trabalho. Preservar o caminho geral para tamanhos diferentes, sobreposição, acessos não alinhados e buffers cuja propriedade não foi confirmada. Na 330, separar a preparação e o trabalho fora do laço antes de tentar paralelizar cópias pequenas. A 330 e a 426 permanecem desativadas por padrão.

**Coleta independente** · Mesmo APK, 720p, save Normal a 0%, PID 25436, thread 30041, tarefa de apresentação 30052. O RCpc entrou no quadro 6.801. A janela inicialmente prevista de 6.961 a 8.160 teve 10.740 amostras e duas perdas. Ao estender a coleta até o quadro 9.210, outras perdas impediram reunir 1.200 quadros seguidos sem lacunas. O relatório usa o primeiro bloco de **720 quadros consecutivos sem perdas**, de 7.321 a 8.040. Foram 6.358 amostras em 66,18 s, com 24 janelas completas de 30 quadros, sete verificações de imagem positivas e cinco comandos acumulados sem alteração. O trecho inicial com perdas apontou as mesmas quatro funções no topo, em dados parcialmente sobrepostos. Não houve réplica independente.

A política 7 permaneceu a 1,8 GHz nas oito consultas dentro da janela. As políticas 0 e 4 variaram entre 0,48 e 1,3 GHz e entre 1,7 e 1,8 GHz, respectivamente. A temperatura da bateria ficou entre 42,3 e 42,8 °C, com estado térmico 0. O temporizador de CPU coleta amostras do endereço de execução a cada 9,7 ms de CPU da thread. O perfil não foi usado para medir FPS ou estimar um novo custo de CPU da tarefa 0 em milissegundos.

**Reprodução** · Iniciar `python tools/poco_reuse.py profile` com o aparelho desbloqueado e registrar `OriNative`, `OriPerf` e `OriJobs` desde a inicialização. Após abrir a partida, aguardar o marcador de RCpc e os limites da coleta. Executar `python tools/poco_rcpc_profile.py PREFIXO PID --sha256 HASH --frames 720`. O hash corresponde a `lib/arm64-v8a/libboot.so` descompactada do APK conferido no aparelho. O [analisador](tools/poco_rcpc_profile.py) seleciona a primeira janela inteira a partir de 60 quadros após a ativação, alinhada a 120 quadros. Uma perda declarada desloca o início para o próximo bloco completo. O padrão é solicitar 1.200 quadros. A seleção independe do custo medido.

Na biblioteca desta compilação, a tabela dinâmica só nomeia o seletor da 426. As duas implementações internas foram localizadas por correspondência única das seções de código sem relocações de `logic426.o` no segmento executável. Os limites são usados somente para a biblioteca com esse SHA-256. Evidências locais com prefixo `foreground-243-25436-`, arquivos `rcpc-720.json`, `split.json`, `original-plan-with-loss.json`, `pc-symbols.json`, `status.log`, `OriPerf.log`, `OriNative.log`, `OriTextures.log` e `after.png`.

#### Protocolo de medição no Poco

1. Confirmar a versão instalada e medir a referência na cena 299, save Normal a 0%, em 1280 × 720. Repetir o perfil da tarefa 0 depois da ativação de RCpc em uma execução própria. Guardar a identificação da compilação, temperatura, frequências, RAM e estado térmico.
2. Testar primeiro `python tools/poco_reuse.py logic426cost` e depois `logic426`, em processos distintos. Repetir com `logic330cost` e `logic330`. Evitar comandos durante as medições. Cada execução compara 360 quadros de referência, 720 da alternativa e mais 360 de referência. A ativação requer RCpc, imagem recente e apresentação pela tarefa 11. Um salto na sequência, perda da imagem, troca de cena ou da tarefa de apresentação cancela o ensaio.
3. Coletar com o mesmo prefixo `OriJobs.log`, `OriTextures.log`, `OriPerf.log`, `OriNative.log` e, nas execuções sem contadores, `sf.jsonl` de [poco_frames.py](tools/poco_frames.py). Usar `python tools/poco_logic.py PREFIXO PID`. O [analisador](tools/poco_logic.py) separa os tempos de CPU por tarefa dos intervalos apresentados pelo SurfaceFlinger e compara as duas referências. O teste de CPU não emite FPS.
4. Confirmar um eventual ganho em repetições sob condições térmicas semelhantes e depois no percurso com movimento, salto, aterrissagem e transição. Manter as alternativas desligadas por padrão até essa validação.

#### Compilação para Android

O port atual já produz instruções ARM64. A recompilação das unidades do Unity e de GameAssembly a partir da versão Windows conserva a representação do estado de CPU, as tarefas cooperativas, a interface Win64 e a tradução D3D11 para Vulkan. Mudar as flags de todas as unidades pode alterar o custo de funções específicas, mas mantém essa arquitetura.

Com o projeto editável do Unity, seria possível gerar código específico para Android com [IL2CPP](https://docs.unity3d.com/6000.0/Documentation/Manual/il2cpp-introduction.html) e selecionar [Vulkan no player Android](https://docs.unity3d.com/2022.3/Documentation/Manual/class-PlayerSettingsAndroid.html). Seria preciso também adaptar os plugins nativos, os shaders e a integração com a plataforma. A instalação da Steam contém a versão compilada. Os 30 FPS ainda exigiriam validação física.

### 0.20.42 · Teste de paralelismo entre as tarefas 0 e 11

O APK 720p do commit `eabc7fd` tem SHA-256 `fc07ba0bab07ce919b794f4c840ec30cdb1698209c014141cff83306abfc6bb6`. A biblioteca DXVK mantém o hash da 0.20.41. As duas versões têm cópias locais verificadas. O modo dual é experimental e fica desligado no ícone do aplicativo.

O [escalonador](android/workers.h) guarda TLS, pilha, registradores, eventos e erro de cada tarefa num único executor. Para sobrepor trabalho sem dar acesso concorrente a essas estruturas, o novo [executor de desenho](android/managed/dual.c) recebe apenas o contexto nativo e os argumentos escalares copiados de Draw, DrawIndexed, DrawInstanced ou DrawIndexedInstanced. Ele não acessa a pilha do jogo. A [ponte gráfica](android/guest_dx.h) espera a conclusão antes de outra chamada D3D, ao voltar à tarefa 11 ou passar a uma terceira tarefa. O retorno original é preservado. A ponte não delega Map, Unmap, gerenciamento de memória, apresentação ou liberação de objetos.

O teste só admite um envio por quadro. A tarefa 11 precisa ter sinalizado um evento ou semáforo que acordou a 0, que ainda deve estar pronta. A ordem normal do escalonador é mantida. O contador de sobreposição mede a interseção em tempo decorrido da chamada nativa com o intervalo em que a 0 tem o controle, até a primeira barreira. Não mede ocupação simultânea dos núcleos. O tempo após o sinal mede CPU do emissor até o fim da fatia ou a apresentação, enquanto a observação está ativa. Ele não prova independência nem cobre todos os mecanismos de sincronização.

**Teste isolado no Poco.** O [ensaio ARM64](tools/test_dual_android.py) executou a troca real de pilhas com sinais programados e uma chamada gráfica simulada que espera confirmação da outra thread. Houve 240 interseções em 240 envios e 481 retomadas da tarefa principal, com os valores esperados de TLS e de erro. Cancelamento por troca de cena e geração e bloqueios por falta de RCpc ou imagem recente passaram. A sincronização forçada torna o teste inadequado para medir FPS.

**Protocolo na partida.** Depois de abrir o save Normal a 0%, manter os controles parados na cena 299. Com RCpc ativo e imagem recente da visita, medir quatro janelas de 120 quadros. Nas duas centrais, permitir o envio a outra thread. Na primeira e na última, registrar as oportunidades em série. A saída do intervalo desativa o teste. Uma mudança da cena, da identidade da tarefa de apresentação, da sequência de quadros ou uma falha do desenho invalida o ensaio.

Para reproduzir, usar `python tools/test_dual_android.py --device` com o jogo fechado e iniciar a versão pelo comando `python tools/poco_reuse.py dual`. Coletar OriNative, OriJobs e OriTextures para o PID desde a abertura e gravar a camada SurfaceView com [poco_frames.py](tools/poco_frames.py). Executar `python tools/poco_dual.py PREFIXO PID --display` com os sufixos `OriNative.log`, `OriJobs.log`, `OriTextures.log` e `sf.jsonl`. Os intervalos externos usam limites Live internos a cada condição, sem misturar comandos ou cenas. As medições do escalonador são de diagnóstico.

#### Resultado no Pântano Tinteiro

**A 0.20.42 deslocou 240 chamadas de desenho para outra thread, mas mediu zero interseções com a tarefa principal.** Mantive o modo dual desligado por padrão. A 0.20.42 ficou instalada e o jogo foi encerrado depois da validação com 8% de bateria.

No PID 20633, a thread 26924 executou o Unity. A tarefa 11 tinha identificador virtual 26935 e a auxiliar OriDraw11 recebeu o TID 4428. A abertura exibiu 32,58 FPS em 69,33 s. O primeiro save Normal a 0% chegou à cena 299 no quadro 5.889. Durante a transição, as amostras em 5.900, 6.000 e 6.100 foram escuras, com pausa da tarefa 11 no quadro 6.126. Em 6.200 havia 546 pontos com cor. Ori apareceu sobre a plataforma antes e depois da comparação.

RCpc entrou em 7.101. O ensaio começou em 7.320 e terminou em 7.800. Os quatro comandos de menu e os 6.626.725 blocos BC7 permaneceram constantes durante a medição. O SurfaceFlinger confirmou os seguintes intervalos em 1280 × 720.

| Condição | Quadros do log | Intervalos | Duração | FPS | Média | p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Antes de RCpc | 6.492 a 7.050 | 557 | 56,57 s | 9,85 | 101,55 ms | 124,80 ms |
| Referência inicial | 7.322 a 7.414 | 91 | 7,98 s | 11,41 | 87,67 ms | 124,46 ms |
| Desenho em outra thread | 7.460 a 7.644 | 183 | 16,10 s | 11,36 | 88,00 ms | 107,93 ms |
| Referência final | 7.692 a 7.785 | 92 | 8,01 s | 11,49 | 87,07 ms | 111,67 ms |
| Depois do ensaio | 7.832 a 8.532 | 699 | 60,57 s | 11,54 | 86,65 ms | 116,13 ms |

Nas janelas completas, o contador do Unity mediu 86,97 ms por quadro em série e 87,18 ms com envio permitido. A thread Android que executa o Unity consumiu 84,79 e 84,52 ms de CPU por quadro, respectivamente. Não há evidência de melhoria. A amostra é curta para concluir que houve regressão. O 1% low foi 3,63 FPS antes de RCpc e 6,39 FPS depois do ensaio. Os demais trechos individuais têm menos de 500 intervalos. Nenhum trecho permite calcular 0,1% low pelo critério de cinco intervalos na cauda.

No minuto com a instrumentação das duas tarefas já desligada, o máximo foi 190,95 ms. Todos os intervalos excederam 33,33 ms. Foram 84,12 ms de CPU por quadro na thread do Unity e 0,124 ms decorridos em Present em 600 quadros completos. RSS mediano de 2.114 MiB. Frequências medianas de CPU das políticas 0, 4 e 7 em 0,6, 1,8 e 1,8 GHz. A bateria ficou entre 43,1 e 43,4 °C na comparação e chegou a 43,7 °C ao final, com estado térmico Android 0. Sem medida de frequência ou tempo da GPU. O aviso final da coleta sobre `/proc/20633` ocorreu depois do intervalo medido, no encerramento do jogo. Não repeti o percurso com movimento nesta versão.

#### O que a ordem dos sinais permite

Nas duas referências somadas, cada tarefa terminou 240 fatias em espera e sinalizou a outra 240 vezes. Os valores abaixo são médias de CPU por quadro. O medidor só conta o sinal se o destinatário já estiver aguardando o evento ou semáforo naquele instante.

| Tarefa na referência | CPU total | CPU do emissor após o sinal | Chamadas de cópia por quadro¹ | Maior cópia¹ |
| --- | ---: | ---: | ---: | ---: |
| 0, lógica | 55,566 ms | 55,554 ms | 1.015,5 | 14.548 bytes |
| 11, renderização | 28,908 ms | 0,220 ms | 2.558,9 | 5.152 bytes |

¹ Contagem na função `F_1611caa80`. A unidade 330 medida na 0.20.41 tem outro laço.

A 0 acordou a 11 cedo na sua fatia. Quando a 11 acordou a 0, já restava pouco trabalho até a próxima fronteira medida. O ensaio aproveitou esse segundo sentido. A 11 cedeu a execução mais cedo nas 240 tentativas e deixou de estar registrada em espera quando a 0 emitiu o sinal seguinte. Por isso, o contador de sinais observados da 0 caiu a zero no tratamento.

O gasto medido dentro das 240 chamadas da auxiliar somou 2,186 ms decorridos, em média 9,11 μs por envio. A variação de CPU da thread auxiliar em `schedstat` foi 22,11 ms, com 20,83 ms na fila do sistema. A janela do contador de CPU é mais ampla e inclui trabalho fora da chamada, como a sincronização. Os tempos na fila do sistema são medidos separadamente. A barreira também encerra a oportunidade se o escalonador escolher uma terceira tarefa. Os contadores não separam essa causa de uma chamada que termina cedo demais ou de uma nova operação gráfica logo após o envio.

Mesmo com sobreposição perfeita, mantendo o custo de cada tarefa e ignorando todos os demais custos, 55,566 ms limitariam este modelo a **18,0 FPS**. A tarefa principal ainda precisaria liberar pelo menos 22,23 ms por quadro, aproximadamente 40% do seu custo. Isso não é um limite físico do aparelho. O próximo candidato é a saída da 0 imediatamente após sinalizar a 11. Antes de executar trabalho do próximo quadro em paralelo, mapear o produtor, o consumidor, o proprietário e a duração de cada buffer. A sinalização por si só não prova que as regiões de memória estão independentes.

#### Cópias com dados privados no aparelho

O [experimento de lotes](tools/poco_streams.py) usa somente as contagens e os volumes médios das referências. Gera duas sequências sintéticas, com 1.015 e 2.559 chamadas de tamanhos quase uniformes em 1.602.277 e 3.797.329 bytes. A [rotina de lote](android/managed/copy_batch.h) verifica os limites, recusa sobreposições e agrupa 64 pedidos por vez. Está vinculada somente ao [teste](tools/test_copy_batch.c). Cada resultado foi comparado byte a byte com a origem. Os dados contíguos, o uso de memcpy nativo, o processo via ADB e a ausência de dependências reais impedem extrapolar os tempos para o jogo.

| Limite de participantes | Mediana 1 | Mediana 2 | Mediana 3 |
| --- | ---: | ---: | ---: |
| Duas cópias contíguas, controle | 0,458 ms | 0,398 ms | 0,470 ms |
| 1 | 0,576 ms | 0,489 ms | 0,587 ms |
| 2 | 0,934 ms | 0,508 ms | 0,704 ms |
| 4 | 0,886 ms | 0,504 ms | 1,152 ms |
| 8 | 1,283 ms | 0,722 ms | 1,336 ms |

Três execuções com 20 medições por configuração, ordem rotativa, uma rodada de aquecimento descartada por execução e bateria entre 43,0 e 43,2 °C. Com limite de oito, entre quatro e seis threads chegaram a consumir trabalho no lote mais distribuído de cada execução. As três medianas pioraram ao passar de um para oito. O resultado orienta a manter essas cópias pequenas em série nos testes seguintes.

Para reproduzir, salvar o JSON do analisador e executar `python tools/poco_streams.py RELATORIO.json --device` com o jogo fechado. Evidências em `build/managed/device-runs/`, arquivos `dual-mock-bb2a2a5d395f.json`, `streams-a8a199c52751.json`, `streams-efacd10a8ed0.json`, `streams-baf6d4a8a458.json` e CSVs correspondentes dos lotes. Prefixo `foreground-242-20633-` para `dual.json`, `sf.jsonl`, `opening-full.json`, `warmup-full.json`, `after-full.json`, `final.csv`, `OriJobs.log`, `OriNative.log`, `OriTextures.log`, `before-schedstat.txt`, `after-schedstat.txt`, `scene.png` e `after-dual.png`. Os testes do PC e a auditoria estão em `build/boot/pc242-*.log` e `build/boot/audit242.log`.

### 0.20.41 · Escalonamento de trabalho nativo em ARM64

O APK do commit `0236738` tem SHA-256 `e956976f9b640f6ba9d72764b3e18eec8a0af3b591b9c3bc435f337435a0fd17`. Conferi o hash no aparelho após instalar por cima da 0.20.40. A biblioteca DXVK manteve o hash `986962f90eb06fc4292ec4a08ad6b385516cd7760c4ec0e1430db0cb79ad2b31`. Os dois experimentos ficam desligados ao iniciar pelo ícone.

O [grupo de threads ARM64](android/managed/native_jobs.c) reutiliza até sete auxiliares e inclui a thread que pediu o trabalho. Respeita a máscara de CPU permitida pelo Android. Cada participante retira intervalos disjuntos de uma fila com índice atômico. A thread dona do estado traduzido espera a conclusão do lote antes de voltar ao jogo. Se o grupo estiver ocupado, o chamador faz o trabalho localmente. A administração de TLS, eventos e seções críticas das tarefas traduzidas 0 e 11 continua em série.

**Teste isolado no Poco.** Três execuções de 384 amostras com dados sintéticos e bateria entre 39,6 e 39,7 °C. Cada faixa abaixo mostra as medianas das três execuções. O fator usa o quociente das medianas de cada execução.

| Operação | Um participante | Limite testado | Com o grupo | Fator |
| --- | ---: | ---: | ---: | ---: |
| Cópia de 524.272 bytes | 1,054 a 1,283 ms | 4 | 0,701 a 0,760 ms | 1,46 a 1,69× |
| Cópia de 1.048.560 bytes | 1,288 a 1,456 ms | 4 | 0,896 a 1,083 ms | 1,35 a 1,44× |
| BC7 2048 × 2048 | 45,18 a 46,13 ms | 8 | 13,23 a 13,89 ms | 3,32 a 3,46× |
| BC7 4096 × 4096 | 181,31 a 183,55 ms | 8 | 42,27 a 48,01 ms | 3,81 a 4,32× |

No BC7 2048², oito threads chegaram a executar trabalho útil no mesmo lote. A máscara acumulada dos núcleos amostrados foi `0xff`. Ela registra onde cada participante encerrou seu trabalho e não mede o uso simultâneo. Na cópia de 524.272 bytes o limite de oito foi mais lento que um em duas das três execuções. A divisão de cópias pequenas também teve custo alto. Por isso, o [experimento](android/managed/scheduler.c) limita as cópias a quatro participantes. A primeira integração de textura avalia blocos grandes durante o carregamento, que tem um perfil de custo diferente da partida.

O [teste de integração no aparelho](tools/test_scheduler_android.py) exercitou o laço da unidade 330 com 28 combinações de tamanho e alinhamento. Conferiu bytes, registradores, flags, a saída de uma textura 2048², o cancelamento ao mudar de cena e os limites de acesso. Dezesseis casos passaram pelo grupo, com pico de três participantes na cópia. O código de teste usa buffers próprios. Os dados estão em `build/managed/device-runs/native-check-8b7a0246269d.json` e nos arquivos `native-jobs-*` com sufixos `d7febf1ed857`, `fd9dfb1672a6` e `7d438f75dead`.

Para repetir com o aplicativo fechado, usar `python tools/poco_native_jobs.py --device` e `python tools/test_scheduler_android.py --device`. Abrir uma execução por vez com `python tools/poco_reuse.py scheduler` para cópias ou `python tools/poco_reuse.py pooltextures` para BC7. Capturar os logs OriJobs, OriNative e OriTextures desde a abertura e medir a camada SurfaceView com [poco_frames.py](tools/poco_frames.py). O comando `python tools/poco_jobs.py PREFIXO PID` valida o protocolo de cópias e correlaciona as janelas por frame e thread.

#### Medição na partida da 0.20.41

A cópia só se torna candidata na tarefa 0, no [laço verificado da unidade 330](tools/mobile_jobs.py). Os intervalos precisam estar separados, em memória validada do jogo, com 32.768 a 65.535 elementos de 16 bytes. O último elemento fica na thread original para preservar o estado. O ensaio começa na cena 299 após RCpc, com amostra de imagem positiva. Compara quatro blocos de 240 quadros na ordem referência, experimento, experimento, referência. As verificações de elegibilidade ocorrem nas duas condições. O custo de CPU reportado pelo contador de apresentação inclui apenas a thread do Unity.

No Poco (PID 31893, TID 8110), o primeiro save Normal a 0% abriu com Ori visível. Houve amostras escuras durante a transição em 6.101, 6.200 e 6.300. A amostra em 6.400 e a captura da cena confirmaram imagem. Os 6.626.725 blocos BC7 ficaram constantes durante o ensaio. O RCpc entrou no quadro 7.301. O protocolo se completou entre os quadros 7.320 e 8.280 sem comando adicional.

**Nenhuma das 21.222.889 chamadas contabilizadas teve 512 KiB ou mais.** O total de 3.127.241.344 bytes dá 147,35 bytes por chamada e cerca de 22.107 chamadas por quadro. Os 480 quadros de referência custaram 84,41 ms de CPU por quadro na thread do Unity. Nos 480 com divisão permitida, foram 84,08 ms. As três auxiliares (8229, 8230 e 8231) mantiveram seus tempos em `schedstat`. Zero lotes foram entregues. A diferença entre os dois tempos não mede ganho de paralelismo.

| Trecho parado da cena 299 | Quadros de referência do log | Intervalos exibidos | FPS | Média | p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Antes de RCpc | 6.570 a 7.011 | 440 | 9,91 | 100,94 ms | 132,93 ms |
| Referência inicial | 7.339 a 7.525 | 185 | 11,48 | 87,10 ms | 114,57 ms |
| Divisão permitida | 7.567 a 8.032 | 464 | 11,51 | 86,86 ms | 116,17 ms |
| Referência final | 8.078 a 8.267 | 187 | 11,68 | 85,59 ms | 107,97 ms |

Os limites do SurfaceFlinger usam os registros Live internos a cada trecho e excluem as bordas incertas. Entre 7.339 e 8.267, incluindo essas bordas, foram 927 intervalos em 80,77 s, **11,48 FPS**, 1% low de 5,91 FPS e p95 de 108,49 ms. Todos os intervalos excederam 33,33 ms. A mediana do RSS foi 2.108 MiB. As frequências medianas das políticas 0, 4 e 7 foram 0,48, 1,8 e 1,8 GHz. A bateria variou de 42,4 a 43,0 °C, estado térmico Android 0. A thread do Unity usou 78,06 s em 80,85 s, com 0,62 s na fila do escalonador.

#### Percurso com movimento após o fim do experimento

Com o escalonamento de cópias já desligado, repeti quatro vezes a sequência salto, direita, salto e esquerda perto do save. Foram 240 ms por salto, 670 ms por direção e pausas de 3 s. O contador de comandos passou de 4 para 20. Ori estava visível na plataforma no fim. Houve 766 intervalos exibidos entre os quadros 8.361 e 9.128, em 68,70 s. O teste não avalia todas as transições nem a campanha completa.

| Versão | FPS | 1% low | Média | p95 | Maior intervalo | CPU do Unity por quadro |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.20.35 | 11,07 | 4,15 | 90,30 ms | 116,24 ms | 406,81 ms | 85,99 ms |
| 0.20.41 | 11,15 | 3,93 | 89,69 ms | 116,23 ms | 539,59 ms | 86,13 ms |

Na 0.20.41, 100% dos intervalos excederam 33,33 ms e o p99 foi 157,79 ms. As 720 amostras completas do contador indicaram 0,25 ms em Present. A thread usou 66,93 s de CPU em 68,81 s e esperou 0,69 s na fila do sistema. RSS mediano de 2.161 MiB. Medianas das políticas de CPU 0, 4 e 7 em 0,48, 1,8 e 1,8 GHz. Bateria entre 43,0 e 43,4 °C, estado térmico 0. Não houve amostras suficientes para 0,1% low. Tempo e frequência de GPU não foram medidos nesta sessão. Os avisos sobre o desaparecimento de `/proc/31893` ocorreram ao encerrar o jogo, depois do trecho analisado.

O cenário variou menos de 1% em FPS médio entre as versões, com pior pico e 1% low na 0.20.41. Uma execução por versão com temperaturas diferentes não comprova melhora ou regressão. A medição de movimento não envolve o grupo de cópias. A meta de 30 FPS continua distante. Manter a execução normal com o grupo desativado.

**Plano registrado na 0.20.41.** Medir com RCpc ativo a frequência dos chamadores das cópias pequenas e as dependências entre as tarefas 0 e 11. Procurar lotes independentes em nível de tarefa acima do laço. Disparar uma thread para cada cópia de cerca de 147 bytes agravaria o custo de sincronização. Testar a via BC7 separadamente medindo o tempo de carregamento até a primeira imagem confirmada, com e sem o grupo de oito.

Evidências locais na pasta `build/managed/device-runs/`, prefixo `foreground-241-31893-`, arquivos `jobs.json`, `route-full.json`, `warmup-sample-full.json`, `sf.jsonl`, `final.csv`, `OriJobs.log`, `OriTextures.log`, `OriNative.log`, `before-schedstat.txt`, `after-schedstat.txt`, `scene.png` e `after-route.png`. Testes e auditoria em `build/boot/pc241-*.log` e `build/boot/audit241.log`.

### Referência sem o medidor por tarefa

Poco X6 Pro, APK 0.20.35 do código 6139dca, SHA-256 `c5f01496d4dc3e0fbb9196e283724a06be56a8c27adf92f28faea51c5a2f3a9e`, PID 28132, TID 3903. DXVK com reuso da cadeia de apresentação. Medição externa do SurfaceFlinger com contadores de apresentação, sem amostragem por sinal, Perfetto ou inspeção de malha e passes. No perfil Normal a 0%, a opção RCpc da rotina de cópia entrou no quadro 7.201. Os três trechos vêm da mesma sessão, em ordem fixa e sem controle da evolução térmica.

| Cena 299 | Intervalos | Duração | FPS | 1% low | Média | p95 | CPU por quadro¹ | Bateria |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Parado antes de RCpc | 558 | 56,56 s | 9,87 | 5,09 | 101,36 ms | 132,82 ms | 98,27 ms | 43,7 a 43,8 °C |
| Parado com RCpc | 563 | 48,42 s | 11,63 | 5,60 | 86,01 ms | 107,95 ms | 83,74 ms | 44,0 a 44,1 °C |
| Comandos com RCpc | 761 | 68,72 s | 11,07 | 4,15 | 90,30 ms | 116,24 ms | 85,99 ms | 44,1 a 44,4 °C |

¹ Tempo da thread que executa o Unity em 360, 480 e 600 quadros completos, respectivamente. Amostras insuficientes para 0,1% low. A abertura deu 32,37 FPS e o título 20,27 FPS. Esses trechos têm cargas distintas da partida.

O percurso de 7.925 a 8.687 repetiu quatro vezes salto, direita, salto e esquerda, com pressão de 240 ms para salto, 670 ms para direção e pausas de 3 s, perto do save. O jogo registrou 16 comandos. Houve um pico de 406,81 ms, p99 de 161,08 ms e 99,87% dos intervalos excederam 33,33 ms. A thread executou 65,86 s de CPU em 68,76 s. Apenas 0,12 ms por quadro transcorreram em Present nas janelas medidas. A mediana do RSS foi 2.199 MiB e a do núcleo 7 foi 1,8 GHz. A atividade de GPU atribuída ao UID foi 51,4% em 65,36 s. Esse contador não mede o tempo de GPU de cada quadro. Estado térmico Android 0. O teste não cobre travessias longas nem todas as transições.

Evidência local em `build/managed/device-runs/`, prefixo `foreground-235-28132-`, arquivos `idle-reference.json`, `idle-rcpc.json`, `route.json`, `play-buffers.json`, `scene.png` e `after-route.png`. Logs e dados do jogo permanecem fora do Git.

### Paralelismo e custo das tarefas

O [escalonador](android/workers.h) executa as tarefas traduzidas uma por vez, alternando registradores, pilha, TLS e identificador virtual. O Android e o DXVK têm outras threads. O código de espera, seções críticas e eventos pressupõe um único executor. Executá-lo simultaneamente sem isolar o estado pode corromper a partida.

A 0.20.36 introduziu [contagem por tarefa](android/managed/worker_cost.h) com o relógio de CPU da thread e [conferência independente](tools/poco_workers.py) por janelas de 120 quadros com imagem na cena 299. O empacotamento da 0.20.36 incluiu uma variante sem controle de reuso, com Present a 35,51 ms na abertura. A 0.20.37 passou a verificar o DXVK, mas a Activity foi recriada durante a verificação dos arquivos. A 0.20.38 invalida a superfície antiga e permite nova tentativa. O APK ac1652f instalado teve SHA-256 `31837234266fcf8a546762f725755273581f45d5e0335945830d123b1806b9bb` e o mesmo DXVK da 0.20.35. O início normal foi confirmado no Poco. A troca de Activity foi simulada no teste de geração no PC.

#### Diagnóstico na partida da 0.20.38

No PID 31968, a tela apresentou Ori e os buffers mediram 1280 × 720. A abertura voltou a 32,16 FPS. Os contadores da cena 299 apontam **duas tarefas traduzidas executadas em série na thread Android 3922**. A 0 é a tarefa principal. A 11 emitiu todas as apresentações. Seu custo inclui todo o trabalho feito durante a vez dela. O custo de Present é uma pequena parte desse tempo.

| Quadros completos | Tarefa 0 | Tarefa 11 | Demais | CPU total | Present, tempo decorrido |
| --- | ---: | ---: | ---: | ---: | ---: |
| 6.241 a 6.480 | 58,79 ms | 43,75 ms | 0,49 ms | 103,03 ms | 0,82 ms |
| 6.721 a 6.960 | 61,31 ms | 45,07 ms | 0,31 ms | 106,70 ms | 0,13 ms |
| 7.201 a 7.800 com RCpc | 59,33 ms | 31,02 ms | 0,34 ms | 90,69 ms | 0,14 ms |

RCpc entrou em 7.101. O bloco de transição foi excluído. Novos comandos externos apareceram entre os trechos e a bateria aqueceu. Cada trecho manteve constante seu próprio contador de entrada. O custo da 11 caiu mais que o da 0, mas a sequência não isola causalidade. Não houve repetição automática dos 16 comandos durante essa coleta.

Em cinco janelas após a ativação, as tarefas 0 e 11 consumiram 65,42% e 34,21% da CPU medida. O total alternativo de CPU por quadro foi 90,691 ms, com divergência máxima de 0,013 ms por janela. O SurfaceFlinger mostrou 10,67 FPS em 60,56 s, p95 de 116,33 ms, 1% low de 5,58 FPS e todos os intervalos acima de 33,33 ms. O núcleo 7 teve frequência mediana de 1,6 GHz. Bateria de 44,5 a 44,7 °C e estado térmico 0. Os resultados com instrumentação ficam separados da referência da 0.20.35.

Se cada tarefa mantiver o custo medido e executar sequencialmente seu próprio trabalho, até uma sobreposição perfeita das tarefas deixaria 59,33 ms por quadro, cerca de 16,85 FPS no melhor caso desse modelo. É uma estimativa que ignora dependências, disputa por memória, sincronização e variação de frequência. Para 30 FPS, a tarefa principal precisa liberar pelo menos 26 ms por quadro, aproximadamente 44% do tempo dela. A simples transferência das demais tarefas, fora a 11, liberaria menos de 0,34 ms.

Evidência local com prefixo `foreground-238-31968-` nos arquivos `workers-idle-before.json`, `workers-second-before.json`, `workers-rcpc.json`, `rcpc-display-full.json`, `play-buffers.json`, `OriNative.log`, `OriTextures.log` e `OriPerf.log`.

### Perfil por função e tarefa

A 0.20.39, commit 3f14eed, acrescentou a cada amostra o número da tarefa e o identificador virtual da geração. A leitura no sinal usa uma palavra atômica e dispensa percorrer memória do jogo. O Android do Poco cortou mensagens em 1.023 bytes, deixando sem identificação parte das 96 amostras de alguns pacotes. O analisador rejeitou o log do PID 14112. Essa execução foi interrompida durante a abertura.

A 0.20.40, commit 7ae3ac9, limita cada pacote a 48 amostras. O [teste no Poco](tools/test_cpu_packet.py) enviou 97 pares sintéticos com identificadores de tamanho máximo pelo mesmo código de registro e conferiu os valores e a ordem dos três pacotes, sem perdas. O [analisador](tools/poco_cpu.py) associa as funções aos identificadores da mesma sequência, intervalo e thread. Para reproduzir, usar `python tools/poco_reuse.py profile` com a 0.20.40 fechada. Coletar OriPerf desde a inicialização e executar `python tools/poco_cpu.py LOG PID INICIO FIM --by-worker --image BIBLIOTECA` com a libunityboot.so que gerou o APK. Tratar amostras fora da biblioteca como externas e manter os saldos de perda no relatório.

#### Funções da cena 299 em 720p

Na 0.20.40, PID 18542, TID Android 23346, o primeiro save Normal a 0% abriu com Ori visível. SHA-256 do APK instalado `161a173764484e4423a7f6c0defd7fd2e31c603cca2ead9096c69165e361de17`. O registro de 6.241 a 6.660 abrange 420 quadros em 51,19 s, com quatro comandos acumulados, 6.626.725 blocos BC7 constantes e 5.096 amostras sem perda registrada. Separadamente, houve uma perda entre 481 e 510 e outra entre 3.211 e 3.240. A passagem de 6.061 a 6.090, durante o carregamento, teve 1.453 amostras, 1.194 delas na tarefa principal. Esses trechos foram excluídos da análise abaixo.

A coleta terminou no quadro observado 6.663 com a bateria a 45,5 °C. O primeiro quadro elegível para RCpc era 6.945. **Esta distribuição é anterior à ativação**. As proporções indicam a frequência nas amostras de cada tarefa, sem conversão direta em milissegundos da outra versão.

| Tarefa | Função | Amostras na tarefa | Participação |
| --- | --- | ---: | ---: |
| Principal | `F_1608c3ca0` | 385 de 2.874 | 13,40% |
| Principal | `F_160b0b6b0` | 262 de 2.874 | 9,12% |
| Principal | `F_160896510` | 244 de 2.874 | 8,49% |
| Principal | `F_160b0fb50` | 238 de 2.874 | 8,28% |
| Principal | `ori_standard_copy` | 51 de 2.874 | 1,77% |
| Apresentação | `ori_standard_copy` | 1.384 de 2.206 | 62,74% |
| Apresentação | Fora de libboot.so | 259 de 2.206 | 11,74% |

As tarefas 2 e 5 somaram 16 amostras. As quatro primeiras funções concentraram 39,28% da principal. Na primeira, 89 amostras em +0x1360 e 47 em +0x1368 ficam perto de barreiras de memória num laço de blocos de 16 bytes. A posição da amostra, sozinha, não comprova o custo de cada instrução.

No PC, o [teste do laço da unidade 330](tools/test_copy330_partition.py) executou o código ARM64 de +0x1324 a +0x1370 em memória privada com três blocos em seis ordens. As 6.912 comparações de regiões distintas coincidiram com a referência, incluindo os últimos 16 bytes lógicos. Nos 448 controles com sobreposição e destino à frente da origem, a ordem inversa alterou os dados em todos os casos. A simulação verifica dependências, sem medir desempenho ou provar segurança de execução concorrente. A unidade 426 também passou nas [960 comparações ARM64](tools/test_rcpc_gather.py) da variante isolada. Nenhuma dessas mudanças entrou no jogo.

**Hipótese levantada na 0.20.40** · Medir, por faixa de tamanho, quantas cópias da unidade 330 têm regiões disjuntas e pertencem exclusivamente à CPU. Preservar a ordem para áreas sobrepostas ou compartilhadas, recursos mapeados da GPU e casos sem proprietário comprovado. Confirmar o perfil por função após RCpc. Para sobrepor as tarefas 0 e 11, identificar quais eventos ligam a produção e o consumo de cada quadro e isolar o contexto de cada executor antes de alterar o escalonador.

Evidências locais em `build/managed/device-runs/` com prefixo `foreground-240-18542-` e arquivos `steady-full-owner.json`, `load-owner.json`, `scene.png`, `post.csv`, `OriNative.log` e `OriPerf.log`. Os testes do PC estão em `build/boot/copy330-partition240.log` e `build/boot/gather240.log`.

### Teste separado de texturas BC7

O [decodificador](android/managed/mobile_bc7.c) permite que a thread chamadora e duas auxiliares processem faixas de linhas disjuntas. As auxiliares terminam antes da entrega da textura. O [teste ARM64](tools/poco_bc7_rows.py) com dados sintéticos verificou também a rotina chamada pelo jogo e a recuperação de falha ao iniciar uma thread. Os pixels coincidiram com a saída em série.

| Tamanho | 1 thread | 3 threads | Decisão |
| --- | ---: | ---: | --- |
| 1024 × 1024 | 13,42 ms | 14,44 ms | Manter em série |
| 2048 × 2048 | 52,67 ms | 21,57 ms | 2,44 vezes mais rápido no teste |
| 4096 × 4096 | 208,76 ms | 72,44 ms | 2,88 vezes mais rápido no teste |

Medianas do ensaio local `bc7-rows-56282bd47228.json` no Poco. A opção experimental exige pelo menos 262.144 blocos. A contagem BC7 ficou constante nos trechos de referência da cena 299. O ganho do decodificador não indica aumento de FPS nesse percurso. A opção continua desligada no ícone normal.

Para reproduzir a 0.20.38, compilar com `ORI_COVERAGE=1` e `python tools/apk.py --managed --mobile --profiled --probe-present`. Conferir o APK com `python tools/test_managed.py --check`. Com o jogo fechado e o Poco desbloqueado, escolher um único modo em [poco_reuse.py](tools/poco_reuse.py). Usar `reuse` para a referência, `workers` para medir CPU e `textures` para o ensaio de BC7. Registrar OriNative, OriTextures e OriPerf do mesmo PID e usar `python tools/poco_workers.py PREFIXO PID --first INICIO --last FIM`. Descartar janelas com mudanças de cena, contadores inconsistentes ou amostras incompletas.

## Histórico da comparação de resoluções

**Em 1080p, a partida com comandos teve média de 1,69 FPS em 209,30 s no Pântano Tinteiro, com uma pausa de 17,30 s.** A imagem de Ori apareceu após reabrir o experimento da 0.20.35. Houve duas falhas de carregamento em Full HD nas execuções anteriores. O modo continua experimental.

| Etapa | 1280 × 720 | 1920 × 1080 |
| --- | --- | --- |
| Abertura, com reutilização da cadeia de apresentação | 31,73 FPS na 0.20.33 | 25,58 FPS na 0.20.34 e 25,46 FPS na 0.20.35 |
| Tela de título | 12,02 FPS na 0.20.31 com apresentação original | 20,09 e 20,24 FPS na 0.20.35 com reutilização |
| Pântano, com Ori parado | 7,57 → 8,48 FPS na 0.20.30 com a otimização de CPU | Sem trecho equivalente |
| Pântano, com comandos e carregamento de recursos | Sem trecho equivalente | 1,69 FPS na 0.20.35 |

A abertura é o trecho mais comparável entre as resoluções. A tela de título e a partida têm cargas diferentes, e as versões de teste também diferem no tratamento da apresentação. A resolução padrão continua em 720p.

**Meta de 30 FPS sustentados** · O orçamento é de 33,33 ms por quadro. Na cena 299, todas as apresentações medidas no ensaio A/B/B/A excederam esse valor. O resultado diz respeito ao Pântano Tinteiro com Ori parado no primeiro save Normal a 0%. Caminhar e saltar são verificações funcionais separadas.

## Abertura de referência e estabilidade de memória

O checkpoint local de 1465c08 contém o histórico Git e o instalador assinado da 0.20.29. A repetição da 0.20.29 no processo 7459 caiu em `libGLES_mali.so` antes da medição em jogo, ao criar um buffer de transferência da segunda textura RGBA8 de 2.048 × 4.096, 32 MiB. A pilha inclui `D3D11CommonTexture::CreateMappedBuffer`, `DxvkBuffer::allocBuffer` e `DxvkMemoryAllocator::tryAllocDeviceMemory`. A cópia por memmove da 0.20.28 já havia sido retirada. O problema pode ocorrer na ausência dessa mudança.

As duas quedas da 0.20.28 ocorreram durante a vinculação de memória de buffer. Os deslocamentos 0xa177bc e 0x1be24c4 da Mali voltaram a aparecer. Também houve queda na 0.20.25 ao gravar barreiras. A coincidência de posições do driver justifica investigar o ciclo de vida dos recursos. Ainda faltam dados para atribuir a falha a um limite de bytes, alinhamento ou erro do driver. Há execuções bem-sucedidas com 2.021 MiB reservados.

A 0.20.30 reduziu o tamanho de bloco do alocador DXVK de 32 para 16 MiB, configurável. A cena abriu com 1.975,02 MiB de pico reservado, redução de 45,98 MiB frente aos picos anteriores. Na passagem pela segunda textura havia 1.989.652 KiB reservados e 1.917.317 KiB usados. Logo após a transição o uso chegou a 1.914.978 KiB, como nas referências anteriores. O ganho medido aqui é a redução de reserva. Nenhuma mudança em geometryStreams, no fluxo de vértices ou no conteúdo das texturas. A estabilidade da transição exige mais repetições.

## Experimento com uma rotina ARM64

A função `F_1611caa80` somou 976 das 4.306 amostras de CPU na 0.20.27. A hipótese foi diminuir a serialização no laço que alterna leituras e escritas em blocos de 32 bytes. [A Arm descreve a diferença de ordenação entre LDAR e LDAPR](https://developer.arm.com/community/arm-community-blogs/b/tools-software-ides-blog/posts/enabling-rcpc-in-gcc-and-llvm). O compilador recebeu `-march=armv8-a+rcpc` somente para a variante dessa função. A verificação das 1.481 instruções aceita apenas as 119 substituições LDAR → LDAPR. Escritas STLR, barreiras, registros e desvios se mantêm. O caminho original continua no binário.

O teste em Unicorn compara bytes e registradores em 960 casos, inclusive sobreposições. Essa verificação é sequencial. Ela não demonstra equivalência sob concorrência arbitrária. Por isso a intervenção fica restrita à rotina medida e à CPU com HWCAP_LRCPC. Os outros acessos e locks seguem inalterados.

### Comparação dentro do mesmo processo

Versão 0.20.30, commit c513f76, PID 14397, thread do Unity 17123. SHA-256 do APK `fe6ba30339e4c1531d9e6bbf12a19d4bce0dabea906b8c840015dae14dd915f2`. Bateria de 38,5 °C na abertura. Blocos de 16 MiB nas quatro janelas. Sem inspeção de malha ou passes, amostrador de CPU e Perfetto desligados. Contadores do port, consulta de atividade por UID e leitura externa do SurfaceFlinger ativos em todas as janelas. A significa função original e B significa variante RCpc. O log confirma a mudança em 7.924 e a volta em 9.124. Duas janelas B consecutivas compõem uma exposição à variante.

| Trecho | Quadros Live | Intervalos | Duração (s) | FPS | Média (ms) | p50 | p95 | p99 | 1% low (FPS) | CPU Unity (ms) | Bateria (°C) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A1 | 7.324–7.914 | 589 | 76,66 | 7,68 | 130,14 | 124,53 | 166,03 | 225,14 | 3,38 | 105,44 | 42,1–42,5 |
| B1 | 7.940–8.518 | 577 | 68,58 | 8,41 | 118,85 | 116,22 | 151,13 | 184,64 | 4,55 | 90,55 | 42,5–43,2 |
| B2 | 8.552–9.105 | 552 | 64,49 | 8,56 | 116,84 | 116,22 | 149,26 | 170,10 | 5,35 | 90,17 | 43,2–43,6 |
| A2 | 9.139–9.710 | 570 | 76,54 | 7,45 | 134,28 | 124,55 | 182,63 | 301,40 | 3,04 | 104,68 | 43,6–44,0 |

| Medida | A | B |
| --- | ---: | ---: |
| Intervalos / segundos | 1.159 / 153,194 | 1.129 / 133,072 |
| FPS por tempo total | 7,566 | 8,484 |
| Tempo médio por quadro | 132,178 ms | 117,867 ms |
| CPU da thread principal | 105,060 ms | 90,362 ms |
| CPU fora de Present | 98,916 ms | 84,131 ms |
| CPU em Present | 6,144 ms | 6,231 ms |
| Tempo decorrido em Present | 24,452 ms | 29,704 ms |

Ganho de 12,13% em FPS. As duas janelas otimizadas superaram ambas as referências. A CPU fora de Present caiu 14,785 ms. O tempo decorrido em Present subiu 5,252 ms. As médias de CPU vêm de blocos completos de 360 quadros por trecho e não devem ser somadas ao tempo de exibição. O aquecimento, a ordem fixa e uma única execução limitam a generalização. A média de CPU em B, isoladamente, ainda equivale a 2,71 vezes o orçamento de um quadro.

### Contadores e diagnóstico separado

- O [coletor](tools/poco_frames.py) usa o segundo timestamp de apresentação do SurfaceFlinger, elimina registros repetidos e pendentes e confere a sobreposição do histórico, o PID, a camada e a diferença para Live. O [comparador](tools/poco_trial.py) verifica a cena e o contador de comandos. Para os lows usa-se 1.000 dividido pela média em ms dos intervalos mais lentos, arredondando o número de intervalos para cima. Cada cauda requer pelo menos cinco observações. A série não alcançou os 5.000 intervalos necessários para 0,1% low por condição.
- [Perfetto](tools/poco_trace.py) coletado **depois** das janelas, de volta à referência. Em 11,998 s sem perdas reportadas, a thread principal executou 10,027 s, ficou pronta na fila por 0,315 s, dormiu por 1,406 s e ficou em espera ininterruptível por 0,128 s. Usou 7,454 s no núcleo 7, 2,531 s nos núcleos 4 a 6 e 42 ms nos demais. A segunda thread consumiu 2,846 s. Frequências médias ponderadas de 831, 1.224 e 1.800 MHz nos três grupos. O núcleo 7 permaneceu a 1.800 MHz durante o trace. O estado térmico reportado foi 0. O sensor coletado mede a bateria e não permite excluir limites de frequência por temperatura ou energia.
- GPU entre 265 e 601 MHz, média de 507 MHz no trace. Durante A1, B1, B2 e A2, a atividade por UID foi de 37,47%, 40,59%, 41,88% e 36,55%. Isso sugere cerca de 48 a 49 ms ativos por intervalo exibido, com janelas de contadores assíncronas. O tempo individual de GPU e a ocupação total do chip continuam desconhecidos. Não somar estes tempos aos da CPU.
- RSS médio de 2.085,39 MiB, swap de 476,58 MiB e memória gráfica média de 1.902,87 MiB, com máximo de 1.974,36 MiB no trace. Memória compartilhada pode aparecer em mais de um contador. A bateria reportou em média 2.659 mW, 691 mA e 3,85 V com USB conectado. O consumo é do aparelho. Acesso direto a simpleperf e à frequência Mali via sysfs indisponível nas permissões normais.
- Os quadros 8.000 e 9.000 registram 813 e 815 desenhos, 134 e 132 vínculos de destino, 18 e 17 limpezas e 428 pipelines prontos. O contador de cópias não abrange Map e blits internos. Não há falhas de pipeline nessas amostras. O contador BC7 ficou em 6.626.725 na cena já carregada.

## Validação a quente em uma nova abertura

A 0.20.31, commit 43fa1f1, SHA-256 `5bbf1b54a97848fbba59f49e7db19aa3cc8682d1d2d8b3b41b45f97f054820b0`, iniciou com a bateria a 41,0 °C. O processo 11712 restaurou o perfil 2157. O título teve 12,02 FPS em 16,05 s. O primeiro save Normal a 0% abriu e a memória Vulkan atingiu novamente 1.975,02 MiB. Ori apareceu, saltou, aterrissou e respondeu ao movimento para ambos os lados. O processo foi encerrado manualmente com a bateria a 45,6 °C.

O pedido da cena 299 ocorreu no quadro 6.084. A ativação programada no 7.284 ocorreu durante a tela preta. O quadro 7.700 ainda estava sem cor. A imagem do personagem foi confirmada por captura e a amostra no quadro 7.800 marcou 552 dos 576 pontos com cor. O aparecimento tardio motivou uma condição adicional para a próxima versão.

| Medida no Poco | Resultado da 0.20.31 |
| --- | ---: |
| Janela sem comandos, antes do trace | 7.777–7.884 |
| Intervalos / duração | 106 / 16,022 s |
| FPS / tempo médio | 6,616 / 151,15 ms |
| p50 / p95 / p99 | 149,25 / 190,97 / 296,69 ms |
| Bateria / RSS mediana | 45,3–45,5 °C / 2.115 MiB |
| Frequência observada no núcleo 7 | 1,4 GHz |

O trecho curto não atingiu a duração prevista para uma repetição limpa nem permitiu calcular os lows. A janela completa de CPU de 120 quadros encerrada em 7.920 teve 119,71 ms na thread do Unity, dos quais 7,41 ms em Present. Esse bloco se estende até o início do diagnóstico e fica fora da comparação controlada. A diferença de condições impede atribuir a redução de FPS a uma regressão de código.

O segundo trace durou 6,004 s, com a thread principal em execução por 4,782 s e 222 ms na fila. Médias de CPU de 895, 1.271 e 1.400 MHz por grupo, GPU a 452 MHz entre 265 e 601 MHz, RSS de 2.116 MiB, GPU de 1.894 MiB e swap de 466 MiB. Bateria em média a 2.454 mW via USB. CPU 7 mais lenta e aparelho mais quente são compatíveis com limitação de frequência. Não foi possível determinar a política que restringiu o clock.

### Por que investigar o alocador gráfico

| Origem do despertar da thread principal | 0.20.30 · 12 s | 0.20.31 · 6 s |
| --- | ---: | ---: |
| Serviço de alocação gráfica MediaTek | 477 após 848 ms | 220 após 647 ms |
| Thread de eventos Mali | 96 após 519 ms | 37 após 201 ms |

Na 0.20.31, quatro consultas do SurfaceFlinger na mesma camada durante a carga mostraram 13 IDs de buffer. Em jogo, outras quatro mostraram oito IDs. Todos tinham 1280 × 720. A troca de IDs e os despertares repetidos justificam rastrear a cadeia de apresentação. Isoladamente não identificam o ponto de alocação. O quadro 8.000 registrou 816 desenhos, 135 vínculos, 19 limpezas e 428 pipelines prontos, com zero falhas.

## Versão de diagnóstico 0.20.32

Commit f6f8eeb, APK ARM64 assinado com SHA-256 `eeabe50719da4d2dd7053923bb0421a9aab2dd4e365c453567d70c036d8f1e79`. No modo de partida, a cópia otimizada passa a exigir uma amostra de PixelCopy com cor, solicitada a partir de 1.200 quadros nesta visita à cena. Uma amostra atrasada do menu fica fora do intervalo. O teste ARM64 verifica ausência de imagem, amostra antiga, ativação e retorno à referência. A detecção de cor precisa de confirmação visual do personagem em cada teste.

O diagnóstico de apresentação é opcional. Gerar primeiro a biblioteca com `python tools/dx_android.py --trial --probe-present`, depois acrescentar `--probe-present` aos comandos de APK e verificação da 0.20.31. A biblioteca de referência permanece separada. Ativar `--ez presentprobe true` somente para diagnóstico e analisar o log OriTextures com `python tools/poco_present.py ARQUIVO PID`. O comparador de FPS rejeita logs com essa sonda. Cada registro agrega 120 chamadas do fluxo de apresentação. Recriação pode estar contida na sincronização ou na aquisição, por isso os tempos não são aditivos. Os contadores da fila são assíncronos e usam diferenças entre registros consecutivos.

O PID 13453 restaurou o perfil 2196. Foram observadas 360 apresentações instrumentadas na abertura, cena 307. O primeiro bloco inclui a inicialização. Nos dois blocos seguintes houve 120 recriações por 120 chamadas em cada bloco, sempre após VK_SUBOPTIMAL_KHR. Houve zero VK_ERROR_OUT_OF_DATE_KHR, outros erros ou novas tentativas de aquisição. O tempo médio de recriação por chamada foi de 38,37 e 39,30 ms, quase todo o custo de sincronização com a apresentação anterior. O caminho de recriação chama waitForIdle e reconstrói as imagens. Foram registradas 5,27 e 5,29 submissões de fila por apresentação e 87 passes por apresentação nesses blocos. A medição demonstra o problema na abertura. Nenhum valor foi extrapolado para a partida.

## Experimento de apresentação 0.20.33

Commit e7bcb40, SHA-256 `c33b7a48820a51b3938d27e79083431cf28b389ca13a0e61905d9e0903a913a6`. [A especificação Vulkan permite continuar apresentando com SUBOPTIMAL](https://docs.vulkan.org/spec/latest/chapters/VK_KHR_surface/wsi.html). O ensaio mantém a cadeia válida somente no Poco identificado quando o tamanho solicitado e o tamanho real são ambos 1280 × 720. OUT_OF_DATE, mudança de modo, superfície indisponível e outros erros continuam nos caminhos originais.

O extra de inicialização `--ez presentbench true` ativa a reutilização do quadro 601 ao 1.320. A referência está ativa nos dois lados desse intervalo. O app inicia sem a coleta detalhada de apresentação, sem temporizador de amostragem e sem sondas de malha. Os registros de troca e os tempos acumulados a cada 120 quadros permanecem. [O comparador](tools/poco_swap_trial.py) exclui o trecho inicial de cada modo. Os FPS usam as amostras de Live inteiramente dentro das janelas e os timestamps de exibição. As métricas de CPU e Present usam os blocos inteiros do app. A coleta de SurfaceFlinger solicita 1,1 s entre consultas para diminuir o risco de perder o histórico circular em taxas maiores.

### Resultado da abertura na 0.20.33

| Métrica | Original A1 | Reuso B | Original A2 |
| --- | ---: | ---: | ---: |
| Quadros Live | 281–557 | 775–1.290 | 1.445–1.786 |
| Intervalos / segundos | 275 / 16,17 | 515 / 16,23 | 340 / 20,16 |
| FPS exibidos | 17,006 | 31,733 | 16,861 |
| Média (ms) | 58,80 | 31,51 | 59,31 |
| p50 / p95 / p99 (ms) | 58,09 / 91,30 / 116,24 | 33,18 / 33,40 / 56,84 | 58,10 / 83,12 / 116,22 |
| 1% low (FPS) | Insuficiente | 10,04 | Insuficiente |
| Intervalos acima de 33,33 ms | 93,09% | 6,41% | 97,65% |
| Present (ms) | 35,98 | 6,45 | 36,64 |
| CPU da thread do Unity (ms) | 28,48 | 23,80 | 27,12 |
| Bateria (°C) | 41,9–42,3 | 42,5 | 42,5–42,6 |

O PID 14572 exibiu 87,5% mais quadros por segundo no trecho B que os dois trechos de referência juntos, que tiveram média de 16,93 FPS. O efeito se desfez no retorno ao código original. A abertura ainda tem travamentos pontuais. O processo de diagnóstico 16965 fez duas recriações no bloco inicial e depois nenhuma nos 480 retornos SUBOPTIMAL dos quatro blocos seguintes. A superfície continuou exibindo a animação. A frequência de 30 FPS não pode ser generalizada para a partida.

Para repetir com o APK já instalado, fechar o processo do jogo e executar `python tools/poco_reuse.py compare`. Usar `diagnose` para a coleta separada de contadores com reutilização. Usar `reuse` para uma sessão com reutilização sem a sonda. A abertura habitual pelo ícone mantém a política de apresentação anterior. O inicializador de teste não substitui um processo em execução e não altera os dados do aplicativo.

## Resolução selecionável na 0.20.34

O APK assinado `55061e599c63ad0cd07a29b68c454680b407461e15c46c691564e9b363ec4c42`, commit d59ca0b, usa a resolução virtual do monitor Win64, métricas de janela, WSI Android, saída do DXGI, SurfaceView e ponteiro. A tela física do Android mantém a configuração do usuário. O modo 1080p tem 2,25 vezes os pixels de 720p. Os custos de simulação e de chamadas de desenho não escalam necessariamente com essa proporção.

No PC as 20 suítes foram aprovadas. A de salvamento precisou rodar separadamente após uma falha de alocação do emulador em paralelo. O teste Java de toques cobriu os dois espaços de coordenadas em quatro tamanhos de tela. O teste ARM64 confirmou monitor, cursor e limites.

Com o jogo fechado e o Poco conectado e desbloqueado, [Testar reuso no Poco.cmd](Testar%20reuso%20no%20Poco.cmd) inicia o experimento em 720p sem os contadores detalhados. Se já existir uma sessão, o script a preserva. Uma nova abertura pelo ícone usa 720p com o tratamento original de apresentação. O atalho experimental de 1080p foi retirado após as falhas na transição.

### Medição de resolução na abertura 307

| Métrica | 1280 × 720 · 0.20.33 | 1920 × 1080 · 0.20.34 |
| --- | ---: | ---: |
| PID | 14572 | 21132 |
| Quadros Live dentro de 720–1.320 | 775–1.290 | 745–1.267 |
| Intervalos / segundos | 515 / 16,23 | 521 / 20,37 |
| FPS | 31,73 | 25,58 |
| Média (ms) | 31,51 | 39,10 |
| p95 / p99 (ms) | 33,40 / 56,84 | 41,60 / 41,83 |
| 1% low (FPS) | 10,04 | 12,89 |
| Intervalos acima de 33,33 ms | 6,41% | 66,79% |
| Maior intervalo (ms) | 248,85 | 199,23 |
| RSS mediana (MiB) | 1.255 | 1.961 |
| Bateria (°C) | 42,5 | 41,4 |

A abertura em 1080p ficou 19,4% abaixo de 720p em FPS. As duas janelas usaram a política de reutilização e terminaram antes de qualquer entrada do jogador. Em ambos os casos, o quadro 1.000 teve 101 desenhos, 104 vínculos, dez limpezas e 37 pipelines prontos. A frequência mediana do núcleo 7 era 1,8 GHz nas duas janelas. Versões, sequência de testes e condições térmicas diferentes limitam a comparação. A taxa média pode esconder intervalos isolados muito longos, como mostram os lows e os máximos.

O jogo solicitou 1920 × 1080 e criou alvos de renderização e profundidade nessas dimensões. Três consultas do SurfaceFlinger mostraram buffers de 1920 × 1080. O trecho estendido de 1.259 intervalos teve 25,75 FPS em 48,89 s. Isso confirma a saída em Full HD na abertura, sem assumir que todos os passes intermediários têm a mesma resolução.

A janela de 105,59 s (quadros 323–3.063) teve média de 25,93 FPS, 1% low de 17,26 FPS e p95 de 41,60 ms. A primeira execução em Full HD encerrou antes do menu, no quadro 4.907 da cena 303. O Android registrou SIGSEGV no módulo Mali, nos mesmos dois primeiros deslocamentos das execuções anteriores, seguido de DxvkBuffer::allocBuffer e D3D11CommonTexture::CreateMappedBuffer. O uso de RCpc em 299 ainda estava desligado. A recorrência da falha em versões sem a nova política de apresentação impede atribuí-la diretamente a essa otimização.

| Cena | 0.20.31 em 720p, reservado / usado (MiB) | 0.20.34 em 1080p, reservado / usado (MiB) |
| --- | ---: | ---: |
| 307 | 208,0 / 139,5 | 464,1 / 250,9 |
| 302 | 1.369,9 / 1.289,0 | 1.626,0 / 1.412,3 |
| 303 | 1.722,2 / 1.652,2 | 1.882,3 / 1.688,5 |

Os pares usam o máximo amostrado de cada contador na cena. A 0.20.34 caiu durante a 303, então a última linha não cobre sua carga completa. Mesmo em 302, o aumento de reserva superou o aumento do uso em cerca de 133 MiB. As versões também diferem na política de apresentação, portanto a tabela motiva um experimento de memória e não identifica uma causa única.

## Blocos menores em 1080p na 0.20.35

O commit 6139dca mantém a saída em Full HD e permite selecionar blocos de 8 MiB no alocador DXVK apenas com os dois extras fullhd e pool8 ligados no POCO com pool16 ativo. O teste de 1080p utilizou essa combinação. O modo normal continua em 720p. A política para tamanhos maiores ou iguais a um bloco já aloca o tamanho pedido diretamente. A hipótese é reduzir o espaço que sobra em blocos parcialmente usados. O experimento pode aumentar o número de alocações individuais. Os testes ARM64 cobrem oito combinações de sinalizadores e os casos de retenção e descarte de blocos em cinco tamanhos.

O APK de código 98, SHA-256 `c5f01496d4dc3e0fbb9196e283724a06be56a8c27adf92f28faea51c5a2f3a9e`, passou pelas 20 suítes locais. A instalação no Poco conferiu 159 entradas e 48 fluxos de malha. O PID 3925 recuperou o perfil e alcançou o título. O segundo processo, 16265, também registrou 1920 × 1080 e blocos de 8 MiB.

| Métrica | Abertura 3925 | Título 3925 | Título 16265 |
| --- | ---: | ---: | ---: |
| Quadros Live | 729–1.247 | 5.068–5.394 | 5.075–6.304 |
| Intervalos / segundos | 517 / 20,31 | 325 / 16,18 | 1.227 / 60,63 |
| FPS | 25,46 | 20,09 | 20,24 |
| Média / p95 / p99 (ms) | 39,28 / 41,59 / 49,80 | 49,78 / 58,11 / 58,16 | 49,41 / 50,12 / 58,19 |
| 1% low (FPS) | 11,12 | Insuficiente | 14,36 |
| CPU da thread do Unity (ms) | 22,55 | 49,23 | 48,74 |
| Tempo decorrido em Present (ms) | 16,91 | 0,11 | 0,11 |
| RSS mediana (MiB) | 1.445 | 2.063 | 2.077 |
| Bateria (°C) | 42,3–42,5 | 43,1 | 44,2–44,4 |

Na abertura estendida do PID 3925, 2.717 intervalos em 105,75 s deram 25,69 FPS e 1% low de 15,98 FPS. No título do PID 16265 a janela curta equivalente, de 5.075 a 5.405, deu 20,34 FPS. As janelas curtas se sobrepõem às longas. Os tempos de CPU vieram de 360, 120 e 1.080 quadros de blocos completos respectivamente. A GPU por quadro não foi medida. No título, a thread principal sozinha já excedeu 33,33 ms.

Com blocos menores, a reserva máxima observada na abertura caiu de 464,12 para 275,32 MiB, com uso de 250,90 MiB. Na cena 302 caiu de 1.626,05 para 1.478,51 MiB, uma diferença de 147,54 MiB, com uso próximo de 1.412,30 MiB. As amostras por cena não cobrem alocações breves entre consultas. Na cena 303, a 0.20.35 avançou além do ponto de falha da 0.20.34.

Após selecionar Continuar, o PID 3925 sofreu SIGSEGV com SEGV_ACCERR às 12h29min51 na thread 7021. O último registro de 299, quadro 6.581, mostrou 1.963,23 MiB reservados e 1.923,16 MiB usados. A variante de CPU só poderia entrar a partir de 7.772 e com confirmação de cor. Os três primeiros deslocamentos em libGLES_mali.so foram 0xa177bc, 0x1be24c4 e 0x896854, os mesmos da 0.20.34. A pilha incluiu DxvkBuffer::allocBuffer +344 e D3D11CommonTexture::CreateMappedBuffer. A redução da reserva em 302 não eliminou a falha. Antes de repetir o ensaio de memória, registrar o tamanho e alinhamento de cada buffer de transferência, o tipo de memória, o deslocamento, o estado do mapeamento, o resultado da vinculação e a duração da alocação.

## Partida em 1080p na 0.20.35

A nova execução, PID 16265, TID do Unity 23193, usou o mesmo APK e recebeu comandos do próprio Poco. A cena 299 foi solicitada no quadro 7.140. A tela ainda estava preta em 8.100. Em 8.200, 557 de 576 pontos amostrados tinham cor. A captura mostrou Ori no ar com o controle de direção pressionado. Três leituras da mesma camada do SurfaceFlinger mostraram cinco buffers distintos de 1920 × 1080 durante a partida. A cópia RCpc entrou no quadro 8.401 após nova confirmação de cor. A passagem pela carga após a queda do PID 3925 indica uma falha intermitente.

| Trecho em jogo | Quadros Live | Intervalos | Segundos de exibição | FPS | Média (ms) | p95 (ms) | Máximo (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Início da medição | 8.244–8.507 | 261 | 60,75 | 4,30 | 232,76 | 564,48 | 4.864,63 |
| Trecho seguinte | 8.507–8.540 | 33 | 57,30 | 0,58 | 1.736,50 | 9.031,94 | 13.581,04 |
| Primeiros dois trechos juntos | 8.244–8.540 | 295 | 118,11 | 2,50 | 400,38 | 929,76 | 13.581,04 |
| Trecho final | 8.540–8.598 | 57 | 84,61 | 0,67 | 1.484,35 | 6.141,32 | 17.300,11 |
| Janela completa | 8.244–8.598 | 353 | 209,30 | 1,69 | 592,93 | 3.210,99 | 17.300,11 |

A janela completa usa todos os intervalos, inclusive os que cruzam as fronteiras entre trechos. O p50 foi 166,05 ms e o p99 foi 9.078,43 ms. Todos ultrapassaram 33,33 ms. Amostra insuficiente para 1% e 0,1% low. O contador de comandos passou de 9 a 76. A duração entre as duas leituras de Live foi 211,99 s, incluindo o tempo nas bordas sem uma apresentação completa. Por esse relógio o avanço foi de 354 quadros a 1,67 FPS. O valor principal usa os timestamps dos quadros que chegaram à tela. A medição exclui a captura inicial. As três consultas de dimensões ocorreram na primeira janela. A ação do jogador, o carregamento de recursos e a ativação de RCpc impedem uma comparação controlada com Ori parado em 720p ou entre os trechos.

| Médias nos blocos internos de 120 quadros | 8.281–8.400 | 8.401–8.520 |
| --- | ---: | ---: |
| Tempo fora de Present (ms) | 140,820 | 363,685 |
| Tempo em Present (ms) | 9,867 | 5,825 |
| CPU da thread do Unity fora de Present (ms) | 126,315 | 267,900 |
| CPU da thread do Unity em Present (ms) | 0,148 | 0,303 |

A maior parte do tempo nesses blocos foi gasta fora de Present. O segundo bloco coincidiu com criação de texturas de até 4.096 × 4.096, inclusive buffers para transferência. Houve registros de paralisação em 8.519, 8.520, 8.521, 8.538 e 8.539. Os 120 quadros de cada bloco não cobrem todo o período. No quadro 8.539, o contador de trocas dos workers ficou em 119.934 entre duas amostras separadas por quatro segundos e depois passou a 119.936. As amostras isoladas não identificam a função responsável pela pausa. Nenhuma dessas diferenças isola o custo de RCpc.

A thread acumulou 136,11 s de CPU e 31,45 s pronta na fila em 211,99 s. RSS mediana de 2.559 MiB. Frequências medianas de 1,3, 1,4 e 1,4 GHz nos grupos de CPU. A bateria estava entre 45,4 e 46,0 °C, com estado térmico 0. O núcleo 7 chegou a 1,2 GHz no fim. As amostras não comprovam por que a frequência caiu. A frequência e o tempo de GPU por quadro continuam sem medição nessa janela. O registro é de uso real a quente. Repetir em 720p com a mesma rota e sondas separadas para distinguir o custo da carga de texturas, da cópia e do tempo na fila, antes de mudar a resolução ou o alocador.

Para reproduzir as métricas de exibição no PC, usar `python tools/poco_frames.py build/managed/device-runs/foreground-235-16265-sf.jsonl 16265 --window 8244 8598 --allow-input`. O parâmetro opcional registra o aumento no contador de comandos. O modo padrão continua exigindo uma janela sem comandos novos. Ambos rejeitam mudança de cena, reinício do contador de comandos, amostras pretas e lacunas no histórico de apresentações.

## Arquitetura e próximos experimentos isolados

1. **CPU do Unity** · `android/workers.h` oferece workers cooperativos à tradução. Os 36 workers vistos na transição compartilham uma thread física. O DXVK pode usar outras threads. Mudar a afinidade virtual não cria paralelismo. Antes de usar threads nativas seria preciso separar estado global, TLS, exceções e locks. Um ensaio intermediário possível é desativar somente gfx-enable-gfx-jobs numa configuração privada, verificando o modo efetivo após inicialização. Os contadores de Sleep e exceções foram nulos nas janelas A/B/B/A. Falta isolar o custo de GC, das alocações de objetos, dos saltos indiretos e do GameAssembly.
2. **Próxima função** · Na 0.20.27, 207 das 210 amostras de `F_160b0b6b0` ficaram logo após uma carga LDAR. A proximidade pode refletir atraso de amostragem. [O teste da unidade 426](tools/test_rcpc_gather.py) preserva as quatro chamadas ao seletor, o chamador e 139 instruções salvo seis cargas, e compara 960 casos com pilha, registradores, cursor, sobreposição e desalinhamentos. Só foi executado no PC. Não ampliar a mudança à função vetorial maior sem isolamento. Manter a primeira otimização nos dois braços do próximo A/B.
3. **Apresentação e memória** · Confirmar os retornos de vkQueuePresentKHR e vkAcquireNextImageKHR também na partida e registrar ResizeBuffers. O caminho de SynchronizePresent em DXVK recria a cadeia de apresentação após um retorno diferente de VK_SUCCESS. A mudança optativa só trata o caso SUBOPTIMAL observado no Poco. Verificar a atividade de alocação e a vida útil de buffers na transição. Não suprimir barreiras, tratamento de erros nem a correção da Mali.
4. **Filas e GPU** · Repetir a coleta separada de contadores de fila e tempos de sincronização também em 299. Só testar agrupamento de comandos se houver submissões excessivas. Faltam timestamps Vulkan por quadro. O serviço Perfetto do aparelho expõe memória gráfica e FrameTimeline. O trace da referência não trouxe linhas de FrameTimeline atribuídas ao processo. Os tempos de exibição acima usam SurfaceFlinger.
5. **Validação** · Repetir em condições térmicas próximas, com mais transições, deslocamento prolongado e novas cenas. Confirmar a estabilidade de imagem e da entrada e manter o áudio Wwise desligado enquanto a validação for de desempenho. A cada experimento alterar apenas um fator de cada vez. Interromper testes prolongados se o comportamento térmico mudar e preservar o estado anterior.

## Reprodução local

O relatório se refere à árvore de trabalho com os objetos ARM64, DXVK Native 1.9.2b Android e os recursos já preparados localmente. Os artefatos e os registros brutos ficam fora do Git.

- Gerar a 0.20.31 com ORI_COVERAGE=1 e `python tools/apk.py --managed --mobile --profiled`. A opção profiled escolhe o objeto otimizado de GameAssembly. O amostrador por sinal só liga com samplecpu. Na 0.20.30 foi necessário acrescentar `--rcpc-trial`.
- Validar com `python tools/test_managed.py --check`. O modo `--install-only` usa a atualização assinada, preservando dados. Manter a versão instalada ou subir a versão, sem desinstalar para voltar a um código anterior.
- Com o processo encerrado normalmente, abrir MainActivity com autocheck ligado, inspectpasses, inspectactor e samplecpu desligados. Na 0.20.30 ativar pool16, logbig e rcpcbench para a comparação. Na 0.20.31, no modelo 2311DRK48I com identificador duchamp, pool16 e rcpcplay ficam ligados por padrão. `--ez rcpcplay false` desativa a troca e `--ez pool16 false` escolhe o bloco anterior. O modo rcpcbench tem precedência sobre rcpcplay. Não alternar extras dentro de um processo já iniciado.
- Registrar a camada do SurfaceView com [poco_frames.py](tools/poco_frames.py), [poco_gpu_work.py](tools/poco_gpu_work.py) e os logs OriNative, OriTextures e OriUnwind do mesmo processo. Confirmar a primeira amostra em jogo com uma captura. Em seguida deixar a tela sem comandos. Processar com `python tools/poco_trial.py VERSAO PID PRIMEIRO_QUADRO COMMIT`. Usar o número 230 ou 231 para VERSAO e acrescentar `--play` para a janela da 0.20.31.
- Coletar [Perfetto](tools/poco_trace.py) e [IDs de buffers](tools/poco_buffers.py) em períodos separados da medição. Extrair estados de execução, despertares e frequências com [poco_trace_report.py](tools/poco_trace_report.py). Os tempos de espera são classificados pela origem do despertar. Não medem a CPU do serviço que acordou a thread.
