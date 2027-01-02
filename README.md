# Ori and the Will of the Wisps no Poco X6 Pro

**0.20.57 · [Abertura em 1080p e teste de PGO](docs/estado-0.20.57.md)** · O APK de comparação permite reduzir as apresentações na tela durante o carregamento da cena 307. O experimento exige ativação explícita e fica desligado pelo ícone. A medição de FPS usa a cena 299.

**0.20.56 · [Proteção dos saves, LLVM PGO e Android Performance Analyzer](docs/estado-0.20.56.md)** · Os 14 testes isolados de recuperação passaram no PC e no POCO. Em 02/01/2027 o LLVM gravou o primeiro perfil completo de 1.200 quadros no Pântano Tinteiro. A versão recompilada com esse perfil foi instalada e reabriu a geração 5.127 do jogador. A comparação com e sem PGO usa a mesma cena em cada resolução. A meta é sustentar 60 FPS, de preferência em 1920 × 1080, com 16,67 ms por quadro.

**Resultado do PGO em 720p.** Com Ori parado na cena 299, a média foi de 21,79 FPS sem PGO e 21,60 FPS com PGO. As duas rodadas deram resultados em direções opostas. [Medições de 02/01/2027](docs/estado-0.20.56.md).

**1080p aguarda medição.** Nas [três tentativas de 02/01/2027](docs/estado-0.20.56.md#preparação-do-teste-em-1080p), o monitor encerrou o teste no título. A bateria ficou acima do limite preventivo de 40,2 °C para abrir a partida, mesmo após 24 minutos de pausa. Nenhuma tentativa gerou amostras de FPS com ou sem PGO em 1080p.

**Quanto do port é nativo?** O [inventário do APK de comparação](tools/poco_code_inventory.py) encontrou código ARM64 para todas as 219.799 entradas mapeadas pelos cabeçalhos do projeto. São 158.504 de GameAssembly, 60.964 de UnityPlayer e 331 do inicializador. A contagem não garante a equivalência de cada função, nem mede a porcentagem da campanha jogável. O port ainda usa a camada Win64 e o DXVK para traduzir Direct3D 11 para Vulkan. O áudio Wwise está desativado. A otimização com o perfil do LLVM abrange um subconjunto de 594 funções.

**29/12/2026 · [Estado do port e revisão da auditoria de Clovis e Muse](docs/estado-0.20.55.md)** · O jogo abre e aceita comandos no Pântano Tinteiro. A meta de 30 FPS estáveis em 720p segue aberta. O teste com perfis fictícios confirmou um risco de perda de dados após falha de gravação. A [issue #2](https://github.com/relampin/ori-android-poco/issues/2) acompanha o plano de correções.

**0.20.55 · O Poco passou de 14,87 para 16,49 FPS em movimento em 720p com as 538 funções.** Foi um ganho de 10,9% em um par de percursos com blocos de 8 MiB. As pausas acima de 200 ms caíram de 15 para 11, com a maior ainda em 1,96 s. Em um teste separado com Ori parado, o lote reduziu o tempo de CPU da lógica de 38,44 para 35,35 ms por quadro (8,04%). Acrescentar a rotina 330 levou a 33,20 ms. A meta de 30 FPS ainda está aberta. O [relatório de desempenho](DESEMPENHO.md) explica as condições e os limites de cada teste.

**0.20.53 · A variante do DXVK completou dois percursos em 720p no POCO X6 Pro, com média de 17,25 FPS e 40 pausas acima de 200 ms.** A queda durante a subida se repetiu nas versões 0.20.52 e 0.20.53 com o DXVK original. A transferência por buffer intermediário continua experimental. A meta de 30 FPS permanece aberta. O [relatório de desempenho](DESEMPENHO.md) separa a medição de FPS da investigação dos custos de CPU e texturas.

**A 0.20.51 testou um trecho nativo em C++ da rotina 426.** No Poco em 720p, os controles em repouso marcaram 21,959 FPS e a variante marcou 21,957 FPS. Em outra coleta, durante uma partida livre com carregamento de texturas, a média foi de 14,94 FPS e a maior pausa chegou a 1,62 s. A variante continua opcional. A [análise dos intervalos de apresentação](DESEMPENHO.md) inclui uma falha de carregamento no Mali e explica os limites da comparação.

**A 0.20.50 marcou 17,09 FPS em movimento no POCO X6 Pro em 720p.** A lógica e a renderização já guardam os dados locais de cada tarefa separadamente. O jogo ainda alterna entre elas. A lógica sozinha consumiu 42,69 ms de CPU por quadro no diagnóstico, acima dos 33,33 ms disponíveis para 30 FPS. Com os controles atualizados, houve 15 pausas acima de 200 ms na encosta, ainda na cena 299. Veja as [medições e os limites do teste](DESEMPENHO.md).

**A 0.20.49 registrou 16,00 FPS em movimento no POCO X6 Pro em 720p.** Com Ori parado, as 65 variantes gráficas elevaram a média de 16,14 para 16,61 FPS. A restrição da thread do DXVK aos núcleos 4 a 6 não trouxe ganho. O percurso teve quatro pausas acima de 200 ms. As mudanças continuam opcionais. Veja o [relatório de desempenho](DESEMPENHO.md) para reproduzir os testes.

**A 0.20.48 registrou 16,14 FPS em movimento no POCO X6 Pro em 720p.** O teste opcional de 439 funções do Unity e 99 do GameAssembly reduziu o tempo da lógica de 46,56 para 41,40 ms por quadro na mesma execução, uma economia de 11,07%. O [relatório de desempenho](DESEMPENHO.md) detalha os 2.090 intervalos exibidos, a comparação em repouso descartada por entradas adicionais e os controles necessários para isolar a variação de FPS. Pelo ícone, continuam ativas a 426 e a 610.

**A 0.20.47 mantém a 426 e a 610 na abertura normal em 720p no POCO X6 Pro.** A rotina 330 experimental reduziu o custo de CPU da lógica de 47,30 para 44,81 ms por quadro. Com Ori parado, a média subiu de 16,54 para 17,23 FPS. A meta de 30 FPS continua aberta.

Nos percursos com a 330 experimental, a média ficou em 15,94 e 15,39 FPS. Com o jogo aberto por mais de duas horas, o modo normal registrou 13,61 FPS e uma pausa de 2,16 s. A frequência, a temperatura e a posição foram diferentes, por isso a 330 continua em teste. O [relatório de desempenho](DESEMPENHO.md) separa as comparações de CPU, a exibição em repouso, o movimento e o carregamento.

### Resultados anteriores

**A 0.20.46 registrou 16,37 FPS em movimento em 720p no Poco X6 Pro**, com a lógica da 426 e a cópia da 610 ativas. Dois percursos de salto e deslocamento no Pântano Tinteiro somaram 133,36 segundos, com 1% low de 10,86 FPS e nenhum intervalo acima de 200 ms. A meta de 30 FPS continua aberta. Na 0.20.46, essa combinação exigia ativação explícita.

O [relatório de desempenho](DESEMPENHO.md) traz as condições dos testes e como repeti-los. Na medição isolada da rotina 426 com Ori parado, a média passou de 13,01 para 13,78 FPS. A comparação em repouso com as duas rotinas foi descartada por mudança no contador de entradas.

**A 0.20.45 registrou 11,67 FPS com movimento e saltos em 720p no Pântano Tinteiro, na configuração padrão.** A meta é sustentar 30 FPS.

Em duas comparações com Ori parado, a [cópia experimental de buffers](DESEMPENHO.md) elevou a média de 12,08 para 13,50 FPS. A tarefa de renderização consumiu 38,1% menos tempo de CPU no diagnóstico. O 1% low combinado caiu de 6,72 para 6,27 FPS e três intervalos passaram de 200 ms. Na 0.20.45, essa opção ficava desligada ao abrir pelo ícone.

O port usa código ARM64 recompilado, uma camada de compatibilidade com Win64 e Direct3D 11 sobre Vulkan na Mali-G615. O áudio Wwise está desativado.

[Retomar no Obsidian](../../obsidian/primeiro/Projetos/Ori/Ori%20-%20Retomada%20do%20port.md) · [Diário de testes](../../obsidian/primeiro/Projetos/Ori/Ori%20-%20Di%C3%A1rio%20de%20testes.md)

Este repositório contém o código de compatibilidade, as ferramentas e os testes. As referências ao diretório `build/` e ao Obsidian abrem evidências locais. Os APKs, arquivos de cena e som, bibliotecas compiladas e chaves ficam fora do Git.

## Desempenho e entrada na partida

### Versões 0.20.27 a 0.20.29 · Tempo de CPU na partida

A 0.20.29 abriu o Pântano Tinteiro no Poco X6 Pro a 7,60 FPS. Ori respondeu a salto, aterrissagem e movimento para os dois lados. A 0.20.26 mediu 8,13 FPS com o aparelho mais frio.

Na 0.20.26, a referência sem inspeção foi de **8,13 FPS** em 60,509 s, com Ori parado no Pântano Tinteiro. A medição anterior de 6,78 FPS incluía movimentos e inspeção do personagem.

A 0.20.27 inclui uma busca por faixa para chamadas indiretas e um amostrador opcional. Na cena 299, o amostrador registrou 4.306 posições de execução da thread do Unity em intervalos completos, sem perdas nesse recorte. Dessas, 976 (22,67%) estavam na função de cópia de memória e 69 na busca de chamadas indiretas. A média de 7,08 FPS foi medida com o amostrador ativo e o aparelho mais quente.

Na 0.20.28, uma tentativa de acelerar cópias de memória passou em 960 comparações isoladas de bytes e registradores. O menu fez 13,59 e 12,99 FPS. As duas tentativas de abrir a partida terminaram com SIGSEGV no módulo Mali na vinculação de memória de um buffer do DXVK. Uma falha anterior na 0.20.25 já compartilhava os dois primeiros endereços do driver, com outro chamador. A causa da falha permanece em investigação.

A 0.20.29 restaura o objeto do Unity da 0.20.27, verificado por SHA-256. [A compilação do GameAssembly](tools/mobile_assembly.py) aplica `-O1` a 88 unidades adicionais com pelo menos duas amostras de CPU cada no Pântano. Elas concentraram 370 das 479 amostras do módulo. As opções de ponto flutuante e os símbolos exportados são preservados.

Na única execução da 0.20.29 nesta comparação, o jogo passou do trecho das duas falhas da 0.20.28. A partida continuou pelo menos até o quadro 8.172. O teste foi encerrado manualmente. Ainda falta repetir a entrada para verificar a estabilidade.

| Medição no Poco, com Ori parado e sem inspeção | 0.20.26 | 0.20.29 |
| --- | ---: | ---: |
| Tempo da janela | 60,509 s | 60,558 s |
| FPS médio na cena 299 | 8,13 | 7,60 |
| Temperatura da bateria durante a janela | 38,0 a 38,5 °C | 41,5 a 41,9 °C |
| CPU da thread principal fora de Present | 94,112 ms | 97,593 ms |
| CPU da mesma thread em Present | 5,953 ms | 5,976 ms |
| Duração de Present | 24,393 ms | 26,275 ms |
| Trabalho de GPU do aplicativo | 39,29% em 63,05 s | 37,16% em 58,975 s |

As medições de CPU e de apresentação usam 360 quadros por versão. O trabalho de GPU é a fração de tempo ativo atribuída ao aplicativo pelo sistema. O contador tem janela própria. A bateria é um indicador das condições do teste e não mede diretamente a temperatura do chip. Para isolar o efeito da recompilação, repetir as duas versões na mesma faixa de temperatura e manter o mesmo save, ponto da cena e opções de diagnóstico.

Para localizar custos, inicie o app com `--ez samplecpu true`. Preserve o log OriPerf e a biblioteca da mesma compilação. Use `tools/poco_cpu.py LOG PID INICIO FIM --image BIBLIOTECA`. Desative o amostrador para comparar FPS. A opção `--idle-seconds 60` de [poco_timing.py](tools/poco_timing.py) exige cor na superfície e contador de comandos constante. Use como limite inicial um quadro de superfície do cenário já confirmado na tela. O contador de pixels sozinho não identifica a cena.

### Versões 0.20.25 e 0.20.26 · Geometria do personagem

A 0.20.25 permite inspecionar o modelo com `--ez inspectactor true` ao iniciar a atividade pelo ADB. A [sonda](android/dx/actor_probe.h) identifica a malha pelo hash dos 48.600 índices e distingue o material de jogo pelas variantes do shader. Em cada janela de 200 quadros, ela amostra até quatro desenhos candidatos no contexto imediato. O teste inclui a amplitude dos três primeiros floats do fluxo de vértices e a quantidade de amostras que passaram pelos testes de visibilidade. A ausência de uma medição fica separada de uma cobertura igual a zero. O [relatório](tools/audit_actor.py) pode ser limitado à partida com `--from-frame`. Medir desempenho com essa opção de inspeção desligada.

O primeiro ensaio mostrou 9.016 vértices com a mesma posição na abertura. O buffer tinha passo de 24 bytes e usava a saída de geometria do Direct3D 11. A Mali-G615 informou suporte a `transformFeedback` e ausência de `geometryStreams`. O DXVK solicitava o recurso de múltiplos fluxos mesmo quando só havia o fluxo 0.

A 0.20.26 [ajusta a geração de SPIR-V](tools/mobile_stream0.py) para emitir vértices no fluxo único sem solicitar esse recurso. Ela preserva os offsets, os passos e os índices dos buffers de saída. O teste `tools/dx_check.py --trial --hdr --stream` envia três pontos independentes do jogo para o Poco. Com o mesmo viewport e alvo de cor, o retorno passou de [0 de 18 valores corretos](build/boot/stream225rt.log) para [18 de 18](build/boot/stream226.log). A verificação HDR aprovou 921.600 pixels. A comparação não exige alterações nos arquivos da Steam.

No Poco, a 0.20.25 encerrou durante a transição no [quadro 6.000](build/managed/device-runs/foreground-225-15956-memory.json). A [pilha](build/managed/device-runs/foreground-225-15956-native-summary.log) passou pelo driver Mali em `DxvkBarrierSet::recordCommands`. O material do jogador ainda não tinha sido identificado nessa sessão.

A 0.20.26 mostrou o corpo na [abertura](build/managed/device-runs/foreground-226-22926-opening.png) e em [outra posição da corrida](build/managed/device-runs/foreground-226-22926-opening-motion.png). No primeiro quadro, o [registro de desenho](build/managed/device-runs/foreground-226-22926-OriTextures.log) confirmou a mesma malha, com extensão positiva nos três eixos. O passe `ec17c4fd` teve 1.118 amostras de cobertura. Os relatórios de tempo identificam a inspeção de personagem separadamente.

No processo 22926 do POCO, [Continuar](build/managed/device-runs/foreground-226-22926-save-options.png) reabriu Pântano Tinteiro no primeiro espaço. Houve uma [tela preta durante a transição](build/managed/device-runs/foreground-226-22926-scene299.png), seguida da [partida com Ori e a interface](build/managed/device-runs/foreground-226-22926-player.png). Foram confirmados por toque [salto](build/managed/device-runs/foreground-226-22926-jump-held.png), [aterrissagem](build/managed/device-runs/foreground-226-22926-landed.png), [direita](build/managed/device-runs/foreground-226-22926-right.png), [esquerda](build/managed/device-runs/foreground-226-22926-left.png), [pausa](build/managed/device-runs/foreground-226-22926-pause.png) e [retomada](build/managed/device-runs/foreground-226-22926-resuming.png). A execução foi encerrada manualmente após o teste.

O [relatório de desenho](build/managed/device-runs/foreground-226-22926-OriTextures.actor.json) encontrou o material principal e a malha em 16 amostras a partir do quadro 6.940. Quinze consultas de cobertura retornaram amostras visíveis e uma ficou pendente. O [menu](build/managed/device-runs/foreground-226-22926-menu-perf.json) registrou 11,01 FPS. A [partida](build/managed/device-runs/foreground-226-22926-swamp-perf.json) registrou 6,78 FPS em 60,612 s com a inspeção do personagem ligada. Em 240 quadros completos, a thread principal consumiu 110,81 ms de CPU por quadro fora de Present. A atividade de GPU atribuída ao app foi de 33,16% em 63,315 s. O [pico de alocação Vulkan](build/managed/device-runs/foreground-226-22926-memory.json) chegou a 2.021 MiB. A comparação de desempenho com a 0.20.24 é limitada pela inspeção e pela carga de desenho diferente. A falha no driver não se repetiu nesta execução. Ainda falta avaliar estabilidade, desempenho sem a sonda e progressão além da área inicial.

### Versão 0.20.24 · Cenas 301 e 299

Após a transição da 0.20.23, o POCO consultou `level301`, `level299` e dois arquivos de metadados e solicitou a abertura de 30 arquivos de dados sem registro. O [lote recebido](build/managed/batch-224.json) reúne 38 arquivos, incluindo os complementos das cenas e uma malha de `sharedassets71.assets.resS` identificada na primeira auditoria. As [verificações de pré-carga](build/managed/audit-224-full.json) cobrem 92.556 referências nas duas cenas. A auditoria de malhas conferiu 1.300 referências externas. As 121 entradas existentes foram mantidas na mesma ordem. Os 38 índices novos elevam o total a 159.

O processo 28607 retomou a [partida da versão anterior](build/managed/device-runs/foreground-224-28607-save-options.png) no Pântano Tinteiro. O [registro de leitura](build/managed/device-runs/foreground-224-28607-first-reads.json) confirmou os 38 arquivos novos. O [cenário e a interface](build/managed/device-runs/foreground-224-28607-scene299.png) apareceram. A câmera respondeu aos comandos de [direita](build/managed/device-runs/foreground-224-28607-right2.png) e [esquerda](build/managed/device-runs/foreground-224-28607-left-rest.png). A [pausa](build/managed/device-runs/foreground-224-28607-swamp-pause.png) funcionou. O corpo de Ori permaneceu invisível, inclusive ao [manter Espaço pressionado](build/managed/device-runs/foreground-224-28607-space-held.png). O salto ainda precisa de confirmação visual.

O aparelho apresentou [7,23 FPS em 40,398 s](build/managed/device-runs/foreground-224-28607-swamp-perf.json) na partida. Em uma janela de 120 quadros, a thread de renderização consumiu 105,36 ms de CPU por quadro fora de Present. A atividade de GPU atribuída ao aplicativo foi de 25,1% em 37,04 s. O [pico de alocação Vulkan](build/managed/device-runs/foreground-224-28607-memory.json) foi de 2.021 MiB. A retomada direta evitou o prólogo, portanto esse ensaio não comprova que a falha anterior no driver foi resolvida.

### Versão 0.20.23 · Som de aterrissagem na cena 8

O [último erro da 0.20.22](build/managed/device-runs/foreground-222-26865-managed-traces.json) ocorreu durante `PlatformMovement.OnCollisionGround`. O caminho de som de aterrissagem chegou a `WwiseEventSystem.FireAndForget`. A consulta a `DefaultDevSoundHost` devolveu uma referência nula. A [pilha do Poco](build/managed/device-runs/foreground-222-26865-OriUnwind.log) mostrou o tratador de colisão em `0x1651d9a50` sem um contexto ativo para recuperar a execução.

Nesta versão, a camada ARM64 mantém o contexto de `0x16316b210`. Na compilação com áudio desativado, o [pedido de efeito pontual](build/managed/audio-link-223.json) retorna o identificador inválido 0 e retira um endereço de retorno da pilha. O [teste ARM64](tools/test_mobile_eh.py) verifica o contexto, a entrada de recuperação, os demais registradores e o retorno da rotina de áudio.

No POCO, o processo 9079 chegou ao [menu](build/managed/device-runs/foreground-223-9079-menu.png) a [11,59 FPS](build/managed/device-runs/foreground-223-9079-menu-perf.json) e ao [prólogo](build/managed/device-runs/foreground-223-9079-before-pause.png) a [8,79 FPS](build/managed/device-runs/foreground-223-9079-prologue-perf.json). O comando Pular prólogo [não repetiu os dois erros](build/managed/device-runs/foreground-223-9079-comparison.json) da 0.20.20. As cenas 296 e 288 tiveram [leituras confirmadas](build/managed/device-runs/foreground-223-9079-first-reads.json). As capturas mostraram uma [tela preta](build/managed/device-runs/foreground-223-9079-movement.png) seguida de uma [imagem cinza](build/managed/device-runs/foreground-223-9079-resumed.png). O teste não confirmou deslocamento ou salto.

O último registro foi o quadro 8.954. O Android registrou [SIGSEGV no driver Mali](build/managed/device-runs/foreground-223-9079-native-summary.log) durante a vinculação da memória de um buffer no caminho de criação de uma textura. O local da falha é conhecido. A relação com os dados de cena ausentes permanece em investigação.

### Versão 0.20.22 · Validação da entrada em Unity

A [0.20.21 no Poco](build/managed/device-runs/foreground-221-24029-OriUnwind.log) parou em `WinMain arguments` no quadro zero. A rotina de inicialização do executável remove o nome do programa e entrega o restante a Unity. O port exigia que esse texto estivesse vazio. A 0.20.22 confere o valor UTF-16 exato, incluindo o terminador. O [teste de entrada](build/boot/compat222.log) rejeitou argumento nulo, comando inteiro, texto vazio, argumento incompleto, valor falso e sufixo indevido no modo sem áudio.

O [teste de UnityMain](build/boot/compat222entry.log) chamou a função ARM64 com o texto correto e chegou à verificação do cabeçalho de Unity. Uma página vazia encerra o teste nesse ponto. Com a linha completa, o código reproduziu a recusa da 0.20.21.

O [teste de áudio](build/boot/eh222guardfinal.log) usa as funções ARM64 de `libunityboot.so` e registros IL2CPP simulados. Com a opção desligada, `SoundListener.ResetTracking` leu o campo nulo e chegou ao mesmo endereço de retorno do quadro 6.863, `0x16470d055`. Com `WwiseDisabled` ativo, o método retornou sem ler esse campo. O teste chama o setter diretamente. Ainda falta confirmar no Poco se o jogo aplica a opção e se a transição funciona. A [primeira instalação](build/boot/poco222install.log) foi interrompida por perda da conexão USB antes da troca do APK.

Depois da [reconexão](build/managed/apk-0.20.22-install.json), a 0.20.22 recuperou o perfil 1689. A [animação de carregamento](build/managed/device-runs/foreground-222-26865-startup.png) apareceu e a cena 307 apresentou [26,62 FPS](build/managed/device-runs/foreground-222-26865-loading-perf.json) em 40,5 s. O [diagnóstico no aparelho](build/managed/device-runs/foreground-222-26865-stop.png) registrou a parada no quadro 4.177 da cena 8 antes do menu. O comando Pular prólogo não chegou a ser testado.

### Versão 0.20.21 · Inicialização com áudio desativado

No [quadro 6.863 da versão anterior](build/managed/device-runs/foreground-220-4787-skip-methods.json), a ação Pular prólogo chegou a `SoundListener.ResetTracking` e encontrou uma referência nula ao consultar a sincronização de áudio. [A ferramenta de diagnóstico](tools/audit_skip.py) usa os dois arquivos IL2CPP enviados para identificar métodos e conferir o caminho condicional. Para repetir, execute `python tools/audit_skip.py` com o relatório `*-first-reads.json` produzido por `tools/scene_reads.py`. Os hashes limitam a análise à edição testada.

Quando o port é compilado com `AK_OFFLINE`, a linha de comando inclui a opção `disableAudio=true` reconhecida pelo jogo. O [teste ARM64](build/boot/compat221b.log) conferiu as APIs ANSI e UTF-16, os parâmetros do processo e a separação dos argumentos. O som continua desativado nesta configuração.

### Versão 0.20.20 · Cinco lotes de malhas

Os [48 arquivos recebidos](build/managed/batch-220.json) somam 682.569.180 bytes. A [auditoria anterior à instalação](build/managed/audit-220-mesh.json) conferiu os intervalos de leitura de 1.406 referências externas de malhas, distribuídas em 375 na cena 70, 704 na 296 e 327 na 288. O lote inclui os dados de 149 malhas distintas que estavam ausentes na 0.20.18. O [teste dos índices](build/boot/slots220.log) verificou as 121 entradas da instalação.

Para analisar uma execução, passe o arquivo `*-OriAssets.log` do processo e o recibo de instalação da mesma versão a [scene_reads.py](tools/scene_reads.py). A ferramenta procura o arquivo `*-OriUnwind.log` do mesmo processo, verifica a ordem das entradas e gera um resumo `*-first-reads.json`. O evento `Read` informa o primeiro total de bytes positivo observado ao apresentar um quadro. O total não comprova o desenho do objeto. Para os dois tratadores de exceção observados ao pular o prólogo, `SkipTrace` registra os identificadores das primeiras 24 funções encontradas no desenrolamento da pilha. O relatório marca pilhas truncadas como incompletas.

No POCO, a [instalação](build/managed/apk-0.20.20-install.json) abriu o [menu](build/managed/device-runs/foreground-220-4787-menu-perf.json) a 10,75 FPS e o [prólogo](build/managed/device-runs/foreground-220-4787-prologue-perf.json) a 8,76 FPS. Após **Pular prólogo**, a [medição de 44,52 s](build/managed/device-runs/foreground-220-4787-post-perf.json) registrou 8,02 FPS e 91,76 ms de CPU por quadro fora da apresentação. O [registro de entradas](build/managed/device-runs/foreground-220-4787-post-diagnostics.json) chegou a nove comandos. A [captura](build/managed/device-runs/foreground-220-4787-movement.png) ainda mostra o cenário inicial sem o personagem.

Os [contadores do processo 4787](build/managed/device-runs/foreground-220-4787-first-reads.json) registraram leitura dos 48 arquivos de malhas e as duas pilhas completas. Os dois tratadores de referência nula executaram no quadro 6.863. A primeira leitura observada de `level296` ocorreu no quadro 6.865 e a de `level288` no 6.881. As primeiras leituras dos 48 arquivos de malhas ocorreram entre 6.866 e 6.901. A hipótese de falta desses arquivos perdeu força. A análise da 0.20.21 identificou o primeiro caminho em `SoundListener.ResetTracking`.

### Versão 0.20.19 · Primeiro lote de malhas

O [primeiro lote](build/managed/batch-219-1.json) acrescenta sete arquivos externos. A [nova auditoria](build/managed/audit-219-receipt.json) conferiu os limites dos dados de malha declarados nas três cenas. Na 288 há 327 referências de malhas externas com arquivos disponíveis. Na 296 ainda faltam 115 referências em 41 arquivos. O [leitor do formato estendido](build/managed/audit-219-skin.json) validou os 59 vínculos de SkinnedMeshRenderer das três listas de pré-carga. Todos apontam para malhas com dados disponíveis, inclusive na [instalação anterior](build/managed/audit-218-receipt.json). Isso deixa em aberto a ativação dos objetos e sua exibição na tela. A opção `--receipt` de `tools/audit_mesh_streams.py` limita os arquivos externos aos de uma instalação verificada.

A busca de arquivos agora valida uma vez a pasta comum e compara o nome localmente. O [teste ARM64](build/boot/compat219fix.log) passou com o limite original de 50.000 instruções por chamada, inclusive para as 253 entradas do pacote de cenas. O carregador reconhece a consulta de tamanho `CSharp_AkAuxSendValue_GetSizeOf`. A função do plugin fornecido devolve 16 bytes mesmo antes da inicialização. A ponte verifica as instruções e o hash da biblioteca antes de registrar esse valor. O backend Wwise continua desligado.

A [instalação verificada](build/managed/apk-0.20.19-install.json) produziu [10,95 FPS no menu](build/managed/device-runs/foreground-219-15527-menu-perf.json), [8,51 FPS no prólogo](build/managed/device-runs/foreground-219-15527-prologue-perf.json) e [7,96 FPS depois de Pular prólogo](build/managed/device-runs/foreground-219-15527-post-perf.json). Após o comando, a thread principal consumiu 91,31 ms de CPU por quadro fora da apresentação. O Android atribuiu ao aplicativo 29,84% do intervalo medido como trabalho ativo da GPU. Cada versão teve uma medição por etapa.

No quadro 6.745, dois [tratadores](build/managed/device-runs/foreground-219-15527-OriUnwind.log) registraram referências nulas. O primeiro registro antecedeu a consulta da cena 296 em 1,261 s e o pedido de abertura de `sharedassets76.assets.resS` em 2,809 s. Essa [ordem](build/managed/device-runs/skip-order-217-219.json) se repetiu em quatro execuções. Houve consultas de arquivos já na inicialização, por isso a ordem dos eventos não basta para atribuir uma causa. A [auditoria do processo 15527](build/managed/audit-219-device.json) confirma 41 pedidos de malhas sem arquivo no pacote. Após receber direita e espaço, a [imagem do aparelho](build/managed/device-runs/foreground-219-15527-movement.png) ainda mostra o cenário do prólogo sem o personagem visível.

### Versão 0.20.18 · Cenas 296 e 288

O carregador ARM64, a ponte JNI e o diagnóstico em Java agora agrupam os indicadores dos arquivos em blocos de 63 bits. O [APK instalado](build/managed/apk-0.20.18-install.json) usa 73 arquivos externos, incluindo os 14 novos. A [auditoria de pré-carga](build/managed/audit-218-complete.json) conferiu 47.039 referências da cena 296 e 42.379 da cena 288. A inclusão de `sharedassets266.assets.resS` resolveu as duas últimas referências de textura em cada cena. Essa verificação cobre as referências diretas disponíveis antes da execução.

Com o APK instalado e o aplicativo fechado, `tools/test_surface.py --inspect-prologue` usa o ImageReader do Android e um perfil temporário para enviar sete comandos ao jogo. O [relatório](build/managed/apk-0.20.18-prologue-offscreen.json) separa consultas de caminho, pedidos de abertura de arquivo e teclas consumidas. Para validar a partida, ainda é preciso observar o personagem responder aos controles na tela física.

A auditoria de objetos e de Texture2D não detectava os dados externos de geometria. O [cruzamento das malhas com os pedidos do POCO](build/managed/audit-218-mesh.json) encontrou 139 referências pendentes na 296 e 16 na 288. São 149 malhas distintas em 48 arquivos, com cinco arquivos em comum. As 375 referências externas de malhas na 70 têm dados disponíveis. A leitura dos componentes SkinnedMeshRenderer foi inconclusiva, portanto ainda não se sabe quais malhas pertencem ao personagem.

Para repetir essa análise, passe o arquivo OriAssets.log do teste para [audit_mesh_streams.py](tools/audit_mesh_streams.py) e escolha um novo relatório com `--out`. O [seletor de malhas](tools/select_meshes218.ps1) confere nomes e tamanhos antes de selecionar os arquivos no Explorador. Use `-Lote 1` para os sete da 288, 2 a 5 para os demais da 296 ou 0 para todos. A opção `-Verificar` apenas confere o lote.

O teste isolado consumiu os sete comandos e registrou tentativas de abertura de 296 e 288. O registro de `open` antecede a validação do arquivo. A [última captura da fila](build/managed/device-runs/surface-0.20.18-prologue-12552-frame-10012.png) ainda mostra o cenário do prólogo sem personagem visível. A coleta terminou no quadro 7.532 por limite de diagnóstico.

Na tela física, o [menu e a seleção](build/managed/device-runs/foreground-218-12209-menu-perf.json) rodaram a 10,89 FPS e o [prólogo](build/managed/device-runs/foreground-218-12209-prologue-perf.json) a 7,76 FPS. Após **Pular prólogo**, o [processo 12209](build/managed/device-runs/foreground-218-12209-post-perf.json) apresentou 7,90 FPS por 44,46 segundos. O [contador](build/managed/device-runs/foreground-218-12209-frames.json) passou de 7 a 9 após direita e espaço. A [captura](build/managed/device-runs/foreground-218-12209-movement.png) ainda mostra o cenário do prólogo sem movimento de personagem confirmado.

### Versões 0.20.16 e 0.20.17 · Prólogo

A [cena 70 abriu no POCO](build/managed/device-runs/foreground-216-19728-OriAssets.log) com a 0.20.16. O [menu](build/managed/device-runs/foreground-216-19728-menu-perf.json) ficou em 10,98 FPS. O [prólogo](build/managed/device-runs/foreground-216-19728-prologue-perf.json) ficou em 7,94 FPS durante 68,75 segundos. A thread principal usou 93,21 ms de CPU fora de Present por quadro. O tempo ativo de GPU atribuído ao aplicativo foi 29,5% do intervalo medido pelo Android.

A pausa abriu e a opção **Pular prólogo** [interrompeu a execução](build/managed/device-runs/foreground-216-19728-OriUnwind.log) no quadro 7.556. A 0.20.17 preserva os contextos dos dois métodos da pilha sem proteção. No PC, o [teste de exceções ARM64](build/boot/eh217.log) verificou os pontos de retomada, os tratadores e o acesso inicial em cada continuação. A causa original da referência nula ainda precisa de investigação.

No POCO, a [0.20.17](build/managed/apk-0.20.17-install.json) reabriu o perfil 1533. O [menu](build/managed/device-runs/foreground-217-17410-menu-perf.json) ficou em 10,96 FPS e o [prólogo](build/managed/device-runs/foreground-217-17410-prologue-perf.json) em 7,38 FPS. A confirmação de **Pular prólogo** [ativou os dois tratadores](build/managed/device-runs/foreground-217-17410-OriUnwind.log) no quadro 7.075. O processo [avançou até 8.162](build/managed/device-runs/foreground-217-17410-frames.json), ainda na cena 70, quando o teste foi encerrado. O controle do personagem segue sem confirmação.

O [registro de arquivos](build/managed/device-runs/foreground-217-17410-OriAssets.log) mostra consultas a `level296` e `level288`, ambos ausentes na 0.20.17. A [auditoria](build/managed/audit-217-level296.json) encontrou sete referências a cinco arquivos de metadados ausentes e seis a um arquivo de texturas. O [seletor do primeiro lote](tools/select_scene296.ps1) usa essas evidências locais e inclui três arquivos associados por precaução. A opção `-Verificar` confere o lote sem abrir o Explorador.

Para repetir uma medição, use `tools/poco_timing.py` com a versão abreviada, o PID e os limites de uma janela na mesma cena. A opção `--gpu` recebe o CSV capturado por `tools/poco_gpu_work.py`. O cálculo considera apenas intervalos completos e separa tempo de CPU, duração dos quadros e trabalho de GPU por aplicativo.

### Versão 0.20.15 · Medições no POCO X6 Pro

O [relatório da biblioteca ARM64](build/managed/coverage-0.20.15.json) confirma 158.504 entradas de GameAssembly, 60.964 de UnityPlayer e 331 do lançador no APK instalado. Alguns caminhos contêm [instruções sem suporte](build/managed/opcodes.json), e o [motor de áudio](build/managed/ak-offline.json) segue sem inicialização.

| Janela medida | FPS da aplicação | Tempo de GPU do processo por UID | CPU da thread principal fora de Present |
| --- | ---: | ---: | ---: |
| [Animação inicial](build/managed/device-runs/foreground-215-7625-startup-perf.json) | 24,70 | 41,86% | 21,1 ms |
| [Menu principal](build/managed/device-runs/foreground-215-7625-menu-perf.json) | 11,00 | 30,57% | 60,1 ms |
| [Cenário após escolher Normal](build/managed/device-runs/foreground-215-7625-after-normal-perf.json) | 8,23 | 30,43% | 89,7 ms |

Cada linha combina janelas próximas de duração ligeiramente diferente. A thread principal excedeu sozinha o orçamento de 33,3 ms de um quadro a 30 FPS no menu. A [câmera avançou](build/managed/device-runs/foreground-215-7625-transition.png) e o jogo consultou `level70` sem sair da cena 8. A integração de 14 arquivos na versão 0.20.16 resolveu as pendências da [auditoria de pré-carregamento](build/managed/audit-216-full70.json).

### Versão 0.20.14 · Seleção de dificuldade

A [instalação no Poco](build/managed/apk-0.20.14-install.json) passou pela consulta de perfil virtual. Medi 215 apresentações em 20,220 segundos no [menu](build/managed/device-runs/foreground-214-20342-menu.png), do quadro 5.819 ao 6.034. A média foi de 10,63 FPS, segundo o [relógio do aparelho](build/managed/device-runs/foreground-214-20342-OriNative.log). As [amostras de CPU e memória](build/managed/device-runs/performance-214-20342.log) se referem ao mesmo processo. O contador de bytes de GPU representa memória.

Ao iniciar no [modo Normal](build/managed/device-runs/foreground-214-20342-difficulty.png), o último quadro registrado foi 6.483. O [relatório do Android](build/managed/device-runs/foreground-214-20342-crash.log) aponta uma leitura de endereço zero em `F_1605d64a0+328` após `FormatMessageW`. A camada Win64 reconhecia apenas mensagens do sistema. O Unity usou os indicadores `FROM_STRING` e `ALLOCATE_BUFFER` para formatar a versão do sistema. O [teste reproduziu a falha](build/boot/fmt215red.log) e [passou com a correção](build/boot/fmt215test.log).

### Medição de GPU sem root

O script [poco_gpu_work.py](tools/poco_gpu_work.py) lê o UID do pacote e filtra o serviço de GPU do Android. Para coletar, use `python tools/poco_gpu_work.py --serial SERIAL_ADB --pid PID_DO_ORI --seconds 600`. Os resultados ficam em `build/managed/device-runs/gpu-work-*.csv`. Em uma janela estável da mesma cena, divida a variação de `active_ns` por um milhão de vezes a variação de `uptime_ms`. Multiplique por 100 para obter o percentual de tempo com trabalho do jogo na GPU. Prefira um minuto ou mais devido ao atraso dos [eventos de atividade do Android](https://android.googlesource.com/platform/frameworks/native/+/refs/heads/main/services/gpuservice/gpuwork/bpfprogs/gpuWork.c). A medida não informa quantos núcleos trabalharam simultaneamente.

A [sonda da Mali](tools/mali_probe.py) usa [libGPUCounters da Arm](https://github.com/ARM-software/libGPUCounters) e mede a GPU inteira. Os contadores de ciclos de filas podem se sobrepor. Sem um total de ciclos válido, use os valores brutos.

## Investigação da tela preta no Poco

### Versão 0.20.13 · Correção na tradução de texturas

A [instalação](build/managed/apk-0.20.13-install.json) corresponde ao [APK verificado](build/boot/signed213.log). O [registro da 0.20.12](build/managed/device-runs/foreground-212-12241-frames.json) ainda mostrava tela preta. Na 0.20.13 a [animação azul apareceu](build/managed/device-runs/foreground-213-18350-startup.png) e a [comparação dos dois lados da apresentação](build/managed/device-runs/foreground-213-18350-frames.json) confirmou cor no Direct3D e na tela do Android.

Depois do [logo](build/managed/device-runs/foreground-213-18350-intro.png) houve uma transição preta de cerca de um minuto e meio. O [título em português](build/managed/device-runs/foreground-213-18350-title.png) apareceu, com cor em todos os 921.600 pixels no [quadro 5.500](build/managed/device-runs/foreground-213-18350-OriTextures.full.json). O botão Enter abriu o [menu](build/managed/device-runs/foreground-213-18350-menu.png), a [seleção de partidas](build/managed/device-runs/foreground-213-18350-slots.png) e o [modo Normal](build/managed/device-runs/foreground-213-18350-options.png). O teste chegou à [parada por GetUserNameW](build/managed/device-runs/foreground-213-18350-newgame.png) no quadro 6.406.

A [comparação no Poco](build/boot/validate-spv213.log) executou o mesmo programa independente com as bibliotecas 0.20.12 e 0.20.13. A amostragem de uma textura de duas cores passou de 0 para 921.600 pixels corretos em 1280×720. Desligar a textura devolveu preto nas duas versões. O validador de SPIR-V do NDK aceitou os módulos sintéticos das duas. A diferença foi observada na execução na Mali-G615.

O [gerador da ponte](tools/mobile_bindings.py) constrói o vetor booleano que indica se a textura está ligada com `OpCompositeConstruct`. Os três testes de presença originais continuam ativos. A transformação é feita apenas na cópia de compilação e exige a assinatura da fonte DXVK prevista. [Teste da transformação](tools/test_mobile_bindings.py) e controles no aparelho com [amostragem linear](build/boot/hdr213linear.log), [pontual](build/boot/hdr213point.log), [Load](build/boot/hdr213load.log) e [RGBA](build/boot/hdr213rgba.log).

Para repetir apenas o controle sintético com a biblioteca compilada, executar `tools/dx_check.py --trial --hdr` com o Python do projeto. O teste usa uma fila privada do Android, sem dados do jogo. Para observar o port instalado, `tools/test_surface.py --inspect-frames` coleta até seis miniaturas da fila privada em `build/managed/device-runs`. Nenhum desses dois controles altera as passagens de desfoque ou pós-processamento do jogo.

### Versão 0.20.12 no Poco

O [teste de compatibilidade](build/boot/compat212.log) confirmou o avanço de `GetSystemTimeAsFileTime` em vez de devolver o instante fixo da inicialização. A [comparação da execução Android com o USB](build/managed/device-runs/surface-0.20.12-blur-13561-comparison.json) confirmou 6.060 apresentações e 5.979 leituras pretas. O coletor do PC não reconheceu inicialmente o sufixo `-blur`. Os registros foram [recuperados do mesmo processo](build/managed/device-runs/surface-0.20.12-blur-13561-recovery.json) e o [teste do coletor](tools/test_surface_capture.py) passou a incluir esse caso.

No [registro de texturas](build/managed/device-runs/surface-0.20.12-blur-13561-OriTextures.log), o quadro 4.200 manteve a cor após o desfoque apenas por intervenção do diagnóstico, mas o pós-processamento produziu preto. No quadro 5.500 a intervenção preservou a cor após as duas etapas, a cópia final recebeu cor e devolveu preto. Nos quadros seguintes houve cor residual fora da área ativa do desfoque. Comparar `litInside` na área efetivamente desenhada. O teste experimental `--inspect-blur` nunca serve para confirmar jogabilidade.

### Versão 0.20.11 no Poco

O [teste fora da tela](build/managed/apk-0.20.11-offscreen.json) encerrou com 6.076 apresentações e 5.984 imagens pretas. A [contagem integral](build/managed/surface-0.20.11-OriTextures.full.json) nos quadros 4.200, 5.500 e 6.000 encontrou zero pixels com cor em 1280×720 antes da apresentação. Os [oito pares de shaders monitorados](build/managed/surface-0.20.11-OriTextures.bindings.json) tinham os vínculos Vulkan registrados, sem entradas indefinidas.

No quadro 6.000 a [etapa 34](build/managed/surface-0.20.11-OriTextures.stages.json) manteve 562.596 pixels com cor na área ativa, dos quais 562.578 tinham pelo menos um canal com valor ≥ 1/256. A etapa 36 (`Hidden/DiskBlurTri`) leu essa imagem em `_MainTex`, com `_AlphaTex` e `_AlphaTexHiRes` sem sinal nas amostras. A saída inteira estava preta imediatamente após o desenho. Isso localiza a perda de cor, mas ainda deixa em aberto se o efeito recebeu parâmetros válidos.

### Versão 0.20.10 no Poco

[Instalação verificada](build/managed/apk-0.20.10-install.json) e [testes de tarefas no PC](build/boot/compat210.log) concluídos. Na execução 19288, a [conexão USB caiu](build/boot/run210base.log) após o quadro 2.144, com 2.092 amostras pretas. O [registro recuperado](build/managed/device-runs/surface-0.20.10-19288-recovery.json) chegou a 6.053 apresentações e 5.978 imagens sem cor. O processo terminou sem um marcador de encerramento recuperável. Os [28 desenhos](build/managed/device-runs/surface-0.20.10-19288-OriTextures.stages.json) medidos em quatro quadros confirmaram que a entrada 0 de `002aa93e` tinha 5.632 pontos com cor dentro da área ativa. Suas outras duas entradas estavam pretas e sua saída já estava preta imediatamente após o desenho.

Exemplo de recuperação já executada com o Python do projeto e o aparelho conectado — `tools/recover_surface.py 0.20.10 19288`. Essa ferramenta só lê as tags do processo e combina o registro local. O resultado `confirmed_end` exige os dois marcadores de encerramento. Versões anteriores do teste fora da tela imprimiam esses marcadores apenas na saída USB. Se houver leituras `StageAfter`, analisar com `tools/stage_probe.py build/managed/device-runs/surface-0.20.10-19288-OriTextures.log`. Não iniciar outro controle enquanto o anterior estiver ativo.

### Versão 0.20.9 no Poco

O [controle](build/managed/apk-0.20.9-offscreen.json) terminou com 5.981 imagens pretas em 6.054 apresentações. Com o componente `fadeWhileSceneIsLoading` desativado em uma cópia temporária de `level3`, o [segundo teste](build/managed/apk-0.20.9-fade-offscreen.json) terminou com 5.978 imagens pretas em 6.069 apresentações. Os dois usaram o mesmo APK e chegaram ao limite do diagnóstico. O teste descarta essa alteração isolada como solução.

O [registro de eventos](build/boot/intro209.log) compara a inicialização a partir da primeira exceção em `AudioDeviceOptions.OnEnable`. Há 17 pedidos de níveis na mesma ordem. O campo `scene` da [comparação de quadros](build/managed/device-runs/surface-0.20.9-comparison.json) reflete o último pedido de arquivo, como mostra [surface.c](android/managed/surface.c). A ativação do título e o término da introdução seguem sem confirmação.

No [quadro 4.200](build/managed/surface-0.20.9-OriTextures.log), a entrada 0 do shader `002aa93e` tinha cor em 8.218 de 9.216 pontos. O destino voltou preto na entrada principal do pós-processamento `3fdccbac`. O desenho de tela usou somente a entrada 0, também preta. Os números dos destinos mudam com a sequência de desenhos. Comparar por assinatura e posição na sequência. Cada leitura cobre uma grade, e cor fora da área ativa não demonstra que a cena está visível.

### Versão 0.20.8 no Poco

A [instalação](build/managed/apk-0.20.8-install.json) e o [teste fora da tela](build/managed/apk-0.20.8-offscreen.json) confirmaram a execução na Mali-G615. Na cena 8 o controle parou no quadro 3.692, depois de 3.605 imagens sem cor e 518.158 chamadas de desenho. O [último quadro amostrado antes da apresentação](build/managed/surface-0.20.8-OriTextures.log) foi o 3.600, preto. O [limite de 40 tarefas](build/managed/surface-0.20.8-OriUnwind.log) impediu a amostragem do quadro 4.200. Durante parte do controle o [aplicativo de tela](build/managed/device-runs/foreground-overlap-28606-OriNative.log) também esteve ativo. Os horários e o consumo de recursos dessa execução não servem de referência para medir desempenho.

### Versão 0.20.8 no PC

O [APK de diagnóstico](build/Ori-Diagnostico-0.20.8.apk) foi [assinado e conferido](build/boot/signed208.log). A coleta opcional agora inclui o quadro 4.200. O [código da ponte gráfica](android/dx/pixel_probe.cpp) registra a assinatura do shader de pixels, as primeiras 32 entradas declaradas e vinculadas e identificadores locais das texturas. A [análise dos registros](tools/render_metrics.py) indica o último desenho observado que gravou em cada entrada, dentro do mesmo quadro. Pode haver outras gravações entre as amostras.

O [teste fora da tela](tools/test_surface.py) salva o progresso por linha. Os eventos do processo são coletados a cada 12 segundos em `build/managed/device-runs`. Os [testes da coleta](build/boot/capture208final.log), da [identificação de variantes](build/boot/shaderSlots208final.log) e dos [desenhos por quadro](build/boot/renderMetric208final.log) passaram no PC.

Com o Poco conectado e o app fechado, o próximo teste compara dois modos do mesmo APK. O primeiro mantém a transição de carregamento. O segundo desativa apenas esse componente numa cópia temporária de `level3`.

```powershell
$python = ".local\venv\Scripts\python.exe"
& $python tools/test_managed.py --install-only
& $python tools/test_surface.py --inspect-passes
& $python tools/test_surface.py --inspect-fade
```

Para cada execução, verificar se o relatório em `build/managed` contém a marca `Bounded` e se os dados da cena 8 chegaram. A mensagem “Sem imagem variada no teste limitado” indica que o teste chegou ao fim sem detectar variação. Uma desconexão pode deixar dados parciais sem a marca de conclusão. Comparar os quadros 4.200, 5.500 e 6.000 disponíveis nas duas execuções, observando a cena efetivamente carregada. Um quadro com cor ainda exige confirmação visual do menu e dos controles.

### Versão 0.20.7 no Poco

A [instalação](build/managed/apk-0.20.7-install.json) foi verificada. A conexão USB caiu durante o [teste de controle](build/managed/surface-0.20.7.log), depois de 4.896 quadros e 4.685 imagens sem cor. A [comparação das versões 0.20.4, 0.20.6 e 0.20.7](build/managed/device-runs/comparison-204-206-207.json) mostrou as mesmas contagens de amostras com cor em cinco destinos intermediários. As quatro medições finais disponíveis saíram pretas. O [registro de áudio](build/managed/device-runs/207base-28267-OriAudio.log) ainda mostra falhas de inicialização do Wwise. Após a reconexão, o [registro recuperado](build/managed/device-runs/207base-28267-OriSurface.log) mostrou que o diagnóstico chegou ao quadro 5.633. A [parada](build/managed/device-runs/207base-28267-OriUnwind.log) ocorreu pelo limite de tarefas. Esse controle não permite avaliar o efeito de desativar a transição.

### Versão 0.20.7 no PC

O [APK ARM64](build/Ori-Diagnostico-0.20.7.apk) foi [assinado e conferido](build/boot/signed207.log). A versão instalada no Poco durante essa análise foi a 0.20.6. A 0.20.7 reconhece a saída de erro da chamada `CSharp_RegisterGameObjInternal_WithName` quando o Wwise está desligado. O [teste da interface ARM64](build/boot/compat207.log) validou a chamada. A inicialização de áudio e o efeito dessa correção na tela preta ainda precisam de teste no aparelho.

### Testes da versão 0.20.6

Na [sessão em primeiro plano](build/managed/device-runs/apk-0.20.6-29775-frames.json), até o quadro 7.060, todas as 35 leituras do Direct3D e as 103 do Android permaneceram pretas. O [registro gráfico](build/managed/device-runs/apk-0.20.6-29775-OriTextures.log) marcou 224 pipelines Vulkan criados, zero estados inválidos e zero falhas de criação no quadro 7.000. As cinco entradas de tela cheia estavam pretas nos quadros 5.500, 5.900, 6.000 e 7.000. O [registro de leitura](build/managed/device-runs/apk-0.20.6-29775-OriAssets.log) incluiu os novos arquivos da cena 8. Não houve outro pedido de abertura de cena identificado fora da lista. As [exceções de áudio](build/managed/device-runs/apk-0.20.6-29775-OriUnwind.log) continuam ocorrendo.

Interrompi o [teste separado da transição](build/managed/surface-0.20.6-fade.log) por causa da queda de carga do Poco. O último quadro registrado foi 1.899, ainda no carregamento de shaders. O teste não alcançou o menu e não permite concluir se o componente causa o problema. O script agora verifica se a versão regular está em primeiro plano antes e depois de conferir os dados, para reduzir o risco de testes simultâneos.

A [instalação da versão 0.20.6](build/managed/apk-0.20.6-install.json) foi verificada no Poco. A 0.20.5 permitiu recuperar as cinco miniaturas geradas no teste anterior. As miniaturas mostram máscaras de cor e áreas uniformes, sem um menu identificável. Os [contadores do Vulkan](tools/mobile_pipelines.py) distinguem falhas na criação dos pipelines de estados inválidos e da criação dos shaders de Direct3D. O [leitor de resultados](tools/render_metrics.py) mantém as leituras inconclusivas separadas das amostras pretas.

No PC, o [teste da transição do menu](tools/test_title_fade.py) identificou uma referência do componente `fadeWhileSceneIsLoading` em `level3` à cena `kuFlyAway` em `level5`. O arquivo `level8` tem como raiz `questMapScene`. A presença desses objetos nos arquivos não indica se a transição terminou durante o jogo.

Após instalar o APK, `tools/test_surface.py --inspect-passes` testa a composição em uma superfície separada, sem usar a tela do telefone. A variante `--inspect-fade` desativa o componente da transição apenas numa cópia temporária de `level3` que o teste abre em modo de leitura e desvincula do diretório. O [teste em Java](build/boot/fade206.log) confirma a diferença de um único byte e a integridade do original. O app instalado não inclui essa alteração. Nas duas variantes, o teste mede as texturas e a cobertura dos desenhos nos quadros 5.500 e 6.000. Entre os quadros 5.901 e 6.000 ele preserva os destinos de cor para os quais o jogo solicita descarte opcional. A medição termina ao observar 6.050 quadros ou mais.

### Resultados das versões 0.20.3 e 0.20.4

| Versão | Último quadro observado | Amostras do Direct3D | Amostras do Android | Cor na saída |
| --- | ---: | ---: | ---: | --- |
| [0.20.3](build/managed/apk-0.20.3-frames.json) | 7.602 | 36 | 109 | Nenhuma |
| [0.20.4](build/managed/apk-0.20.4-frames.json) | 7.256 | 35 | 105 | Nenhuma |

Encerrei manualmente os dois testes após coletar as medições. Nos quatro quadros com consulta de oclusão, o desenho final cobriu pixels. As cinco entradas de 1.280 × 720 ligadas aos slots 0, 8, 9, 10 e 11 já estavam pretas nos pontos amostrados. A [captura intermediária](android/dx/render_probe.h) encontrou variação de cor em cinco destinos no [quadro 7.000 da 0.20.4](build/managed/apk-0.20.4-resources.log). A opção `--device --inspect-passes` registra até 16 miniaturas de diagnóstico no armazenamento do app. A abertura normal deixa a captura desativada. A medição de cor nas texturas intermediárias não comprova que o menu abriu.

Nos quadros de diagnóstico, a [camada do Direct3D](android/dx_guest.cpp) consulta os primeiros 16 recursos do shader de pixels do desenho final. Ela mede a saída imediatamente após a chamada e compara o resultado com a imagem antes de `Present`. Uma consulta de oclusão mede se alguma amostra passou. Uma falha ou resposta pendente fica marcada como desconhecida. O [teste de análise dos registros](build/boot/coverage203.log) cobre essa distinção e separa vários desenhos no mesmo quadro.

### Resultado da versão 0.20.2

O teste foi encerrado manualmente após 7.383 quadros. Nos [quadros 5.500, 5.900, 6.000 e 7.000](build/managed/apk-0.20.2-resources.log), uma chamada por quadro desenhou no destino da tela. O último destino tinha viewport de 1.280 por 720, shaders de vértices e de pixels e permissão para gravar RGBA. As [35 leituras do quadro final](build/managed/apk-0.20.2-frames.json) não detectaram cor.

### Resultado da versão 0.20.1

A [execução no Poco](build/managed/device-runs/ori-progress-0.20.1-1797257750993-18903.json) passou pela exceção da cena 8 e registrou dois toques em Enter. O teste foi encerrado manualmente depois de 7.160 quadros. No [quadro 6.000](build/managed/apk-0.20.1-frames.json), cinco das 20 leituras de texturas intermediárias apresentaram pixels diferentes. No quadro 7.000 foram oito. O quadro final e a superfície do Android continuaram pretos nas amostras.

A camada ARM64 encaminha as exceções observadas na cena 8 aos três tratadores originais e restaura os registradores da rotina antes de entrar na iteração seguinte. O [teste da tabela ARM64](build/boot/eh201.log) verificou os endereços de 19 rotinas protegidas e os blocos de recuperação de quatro continuações. A [pasta virtual de replays](android/files.h) agora cabe no mesmo perfil privado do app. O [teste de persistência](build/boot/profile201.log) criou um arquivo de teste em `output\ghosts`, reabriu o perfil e confirmou que caminhos vizinhos continuam bloqueados.

### Resultado da versão 0.20.0

A [execução](build/managed/apk-0.20.0-test.json) avançou pelas consultas ao diretório do Windows e chegou ao quadro 5.951. O [registro de exceções](build/managed/apk-0.20.0-unwind.log) mostra que `GhostManager.Start` não conseguiu criar o diretório de replays. Em outro ponto, o código recompilado interrompeu a execução ao encaminhar uma exceção de referência nula na cena 8. As [32 amostras do Direct3D e 92 do Android](build/managed/apk-0.20.0-frames.json) permaneceram pretas.

A [camada de arquivos](android/files.h) responde a [GetWindowsDirectoryW](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getwindowsdirectoryw) e [GetSystemDirectoryA](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getsystemdirectorya) usando os caminhos do Windows virtual. A consulta não expõe as pastas reais do PC ou do Android. O [teste](tools/test_compat.py) cobre tamanho zero, saída pequena, tamanho exato e atributos dos diretórios.

### Resultado da versão 0.19.9

No [teste no Poco](build/managed/apk-0.19.9-test.json), o [Unity abriu a cena 8](build/managed/apk-0.19.9-assets.log) e os três arquivos de dados associados. A função `GetWindowsDirectoryW` interrompeu a execução no quadro 5.334, antes de confirmar a criação do cursor no aparelho. As [26 amostras do Direct3D e 86 do Android](build/managed/apk-0.19.9-frames.json) permaneceram pretas. Na janela da cena 5, o pico amostrado de memória em uso pelo Vulkan caiu de [1.786 MiB](build/managed/device-runs/ori-progress-0.19.7-1797255393960-30104.json) para [1.420 MiB](build/managed/device-runs/ori-progress-0.19.9-1797256380966-13504.json).

O [teste ARM64 com pixels de teste](build/boot/gdipixels198.log) executa a rotina do Unity que cria o cursor, confere a conversão RGBA para BGRA e verifica o ponto de clique depois que as duas imagens temporárias são liberadas. A [implementação](android/cursor_gdi.h) trata os formatos de bitmap e máscara usados nessa chamada. Ela mantém o cursor virtual do jogo em memória e não desenha um ponteiro sobre os controles Android. Os casos de teste cobrem altura negativa, tamanho inválido, descarte e uso de identificadores expirados. Consulte as interfaces [CreateDIBSection](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/nf-wingdi-createdibsection) e [CreateIconIndirect](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-createiconindirect).

O [registro de transferência](build/managed/stage-0199.json) identifica os quatro arquivos da cena 8 verificados no Poco. A [auditoria de referências diretas](build/managed/scene8-0199.json) encontrou 41.608 entradas nos dados e 818 nos recursos internos, sem dependências diretas pendentes. A [seleção de texturas](build/managed/mip-selection-0199.json) aplica o limite de 512 pixels aos atlas selecionados com níveis de detalhe disponíveis. A qualidade pode cair. Os arquivos da Steam permanecem intactos.

### Resultado da versão 0.19.7

O [teste no Poco](build/managed/apk-0.19.7-test.json) abriu as cenas 302 e 303 sem repetir a falha no driver. O Unity consultou `level8` e tentou abrir [dois arquivos de textura adicionais](build/managed/apk-0.19.7-requests.json). O port parou no quadro 5.377 por falta de `CreateDIBSection`. Nenhuma das [26 amostras do Direct3D](build/managed/apk-0.19.7-frames.json) apresentou cor. A versão 0.19.8 serviu para os testes locais do cursor e de memória. As mudanças foram reunidas na 0.19.9 com os arquivos da cena 8.

A [instalação 0.19.7](build/managed/apk-0.19.7-install.json) acrescenta [oito arquivos verificados no celular](build/managed/stage-0197.json). As [referências diretas](build/managed/ui-0196.json) das cenas 302 e 303 somam 17.898 entradas. Todas foram localizadas ou pertencem aos recursos internos do Unity. Esse levantamento não cobre pedidos dinâmicos durante a execução. A [seleção de texturas](build/managed/mip-selection-0197.json) usa níveis de 512 pixels em quatro atlas adicionais de `sharedassets24.assets`.

### Resultado da versão 0.19.6

O [último registro no Poco](build/managed/device-runs/ori-progress-0.19.6-1797254901438-25503.json) chegou ao quadro 5.354. As [26 leituras do Direct3D](build/managed/apk-0.19.6-frames.json) continuaram pretas antes da apresentação. O [driver Mali voltou a falhar](build/managed/apk-0.19.6-crash.log) em `vkBindBufferMemory`, durante a criação de uma textura de transferência. O endereço de chamada foi identificado no binário ARM64 do DXVK. A causa ainda está em investigação.

A versão 0.19.6 usa [níveis menores de 43 texturas](build/managed/mip-selection-0196.json) identificadas nas referências das cenas 302 e 303. Para esse grupo, o tamanho estimado dos pixels e mipmaps em RGBA8 cai de 508.908.956 para 29.709.724 bytes. O limite de 512 pixels pode reduzir a nitidez. A cópia dos metadados é privada e os arquivos da Steam ficam intactos. O [teste ARM64 de exceções](build/boot/eh196.log) também confirma o início de três continuações nos blocos de recuperação dos respectivos handlers.

### Resultado da versão 0.19.5

O [instalador](build/managed/apk-0.19.5-install.json) verifica os 33 arquivos de cena, incluindo o pacote de metadados, e os [três arquivos externos complementares](build/managed/stage-0195.json) das cenas 4 e 5. O port usa uma máscara de 64 bits para distinguir todas as consultas. As rotinas de exceção da cena 5 agora podem chamar o tratamento original do jogo. A [medição do Poco](build/managed/device-runs/ori-progress-0.19.5-1797254166666-20499.json) avançou até o quadro 5.352. O registro mostra [consultas às cenas 302 e 303](build/managed/apk-0.19.5-assets.log) depois da exceção da cena 5. A [pilha da falha](build/managed/apk-0.19.5-crash.log) mostra que o driver Mali parou ao criar um buffer de textura. A tela continuou preta.

### Resultado da versão 0.19.4

O port [verificou os quatro arquivos](build/managed/stage-0194.json) das cenas 4 e 5. A [auditoria das referências de pré-carregamento](build/managed/menu-0194.json) cobre os objetos e as texturas indicadas diretamente na lista de cada cena. O [teste no aparelho](build/managed/apk-0.19.4-test.json) abriu as duas cenas, pediu três arquivos adicionais e parou no quadro 5.393 em uma exceção de referência nula. Os [quadros medidos](build/managed/apk-0.19.4-frames.json) permaneceram pretos.

### Resultado da versão 0.19.3

No [teste da 0.19.3 no Poco](build/managed/device-runs/ori-progress-0.19.3-1797252605283-9094.json), o último registro foi o quadro 8.615. O aplicativo recebeu Espaço e continuou na cena 3 sem exibir o menu. Interrompi o diagnóstico após as medições. O [registro gráfico disponível](build/managed/apk-0.19.3-frames.json) inclui 21 pares de quadros pretos e 140 leituras de destinos intermediários nos quadros 4.450 a 8.000. Dessas leituras, 134 estavam pretas e seis tinham uma cor uniforme em todos os pontos. As primeiras 40 leituras de destinos intermediários saíram do histórico rotativo do Android. A coleta USB agora salva amostras parciais a cada 20 segundos.

O [registro de arquivos](build/managed/apk-0.19.3-assets.log) voltou a mostrar a tentativa de abrir `sharedassets3.assets.resS`. Para testar o carregamento do menu, faltam esse arquivo, `sharedassets4.assets`, `level4` e `level5`. O [seletor](tools/select_scene45.ps1) marca os quatro originais no Explorador. A falta desses dados é uma hipótese para a tela preta que só pode ser testada com os arquivos presentes.

A versão 0.19.3 lê amostras de cor das texturas intermediárias do Direct3D 11 ao trocar o destino dos desenhos em alguns quadros. Os registros `DrawTarget` descrevem os destinos que puderam ser lidos. `DrawPass` conta desenhos, trocas, limpezas e cópias. As amostras são diagnósticas e podem afetar o tempo de quadro.

### Resultado da versão 0.19.2

A [comparação de 32 quadros](build/managed/apk-0.19.2-frames.json) encontrou todos os pontos pretos tanto no buffer de 1280 × 720 antes da apresentação quanto na superfície do Android. Não houve falha de leitura. Na [captura do Poco](build/managed/poco192.png) só aparecem os controles do aplicativo. O último [registro antes de interromper o teste](build/managed/device-runs/ori-progress-0.19.2-1797251924174-32702.json) contém 6.893 quadros, uma tecla consumida e zero pontos com cor. O som permaneceu sem amostras do jogo.

O port aceita [SetDllDirectoryW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-setdlldirectoryw) para os diretórios virtuais reconhecidos e não carrega código externo por esse caminho. A captura de diagnóstico lê o [buffer da cadeia de apresentação](https://learn.microsoft.com/en-us/windows/win32/api/dxgi/nf-dxgi-idxgiswapchain-getbuffer) com uma [cópia temporária](https://learn.microsoft.com/en-us/windows/win32/api/d3d11/nf-d3d11-id3d11devicecontext-copyresource). A comparação considera apenas os quadros com o mesmo número e leituras bem-sucedidas nos dois lados.

### Resultado da versão 0.19.1

O Poco [leu a cena 3](build/managed/apk-0.19.1-test.json) e consultou `level4`, `sharedassets4.assets` e `level5`. O Unity [tentou abrir](build/managed/apk-0.19.1-assets.log) o arquivo `sharedassets3.assets.resS`. Na [lista de pré-carregamento da cena 5](build/managed/preload45-0191.json), sete texturas apontam para esse arquivo e um objeto depende de `sharedassets4.assets`. A execução parou no quadro 4.599 em `SetDllDirectoryW`. A tela continuou preta.

O pacote reconhece o arquivo externo `level3` de 1.769.096 bytes. A [seleção de mipmaps](build/managed/mip-selection-0191.json) inclui seis texturas adicionais da cena 3, com até 1.024 pixels de lado. A economia nessas seis texturas é de 11.534.336 bytes comprimidos. A seleção pode reduzir a nitidez e só altera a cópia privada dos metadados em memória.

O [leitor do plug-in](tools/ak_bridge.py) verifica o SHA-256 de `AkSoundEngine.dll` e examina suas exportações sem carregar a DLL. A versão ARM64 usa as respostas do estado não inicializado para as consultas reconhecidas. A inicialização do Wwise retorna falha enquanto o motor de áudio estiver indisponível. O aplicativo registra separadamente símbolos ausentes, chamadas sem áudio e quadros PCM.

O agendador implementa [SleepConditionVariableCS](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-sleepconditionvariablecs), incluindo a liberação e a retomada da seção crítica ao receber uma notificação ou atingir o tempo limite. A medição da CPU considera os quatro processadores virtuais anunciados na versão móvel.

### Resultado da versão 0.19.0

O [teste no Poco](build/managed/apk-0.19.0-test.json) reabriu o perfil de geração 717 e chegou ao quadro 4.412. A execução passou pela consulta da CPU e parou em `SleepConditionVariableCS`. A tela continuou preta.

A consulta [GetSystemTimes](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getsystemtimes) usa os tempos de usuário e sistema da thread que executa a CPU virtual. O cálculo da ociosidade usa o relógio monotônico. A medição descreve a CPU virtual do jogo, sem estimar a carga total dos núcleos do Poco.

### Resultado da versão 0.18.9

O [teste no Poco](build/managed/apk-0.18.9-test.json) registrou 4.423 apresentações e 47.814 shaders sem erro de criação. O encerramento do Vulkan terminou sem a falha observada na versão anterior. A imagem continuou preta. A [medição](build/managed/device-runs/ori-progress-0.18.9-1797250081898-15460.json) permaneceu sem áudio e o código recompilado parou ao solicitar `GetSystemTimes` na cena 2.

A camada gráfica libera a superfície Android uma vez por criação bem-sucedida. Uma falha ao criar ou consultar a superfície deixa o identificador vazio. O encerramento do jogo registra o motivo antes de liberar os objetos do Direct3D e executar a consulta final do Vulkan. O [teste ARM64 com driver simulado](tools/test_presenter.py) cobre criação, erros, destruição repetida e recriação.

### Resultado da versão 0.18.8

O Poco avançou após consultar o XInput, abriu `sharedassets3.assets` e [consultou a existência de `level3`](build/managed/apk-0.18.8-assets.log). A [falha no encerramento da superfície Vulkan](build/managed/apk-0.18.8-crash.log) impediu a coleta do motivo da parada do código recompilado. A tela continuou preta e o [registro do Wwise](build/managed/apk-0.18.8-resources.log) mostrou erros de carregamento da biblioteca de áudio.

Na [auditoria do pré-carregamento da cena 3](build/managed/preload3-0189.json), 34.062 referências apontam para objetos disponíveis e 866 para recursos de inicialização. Os quatro arquivos de texturas citados diretamente estão disponíveis. A auditoria cobre a lista de pré-carregamento de `sharedassets3.assets`. O arquivo de cena `level3` é separado.

A versão 0.18.8 responde às consultas de [estado do XInput](https://learn.microsoft.com/en-us/windows/win32/api/xinput/nf-xinput-xinputgetstate) da biblioteca legada `xinput9_1_0.dll` com o estado de controle desconectado. A interface de toque continua enviando eventos de teclado.

### Resultado da versão 0.18.7

O [teste no Poco](build/managed/apk-0.18.7-test.json) recuperou o perfil 628 e passou pela consulta do idioma. O [registro de exceções](build/managed/apk-0.18.7-resources.log) identificou a dependência de `AkSoundEngine` também em `GameSettings.Awake`. A execução parou na tentativa de carregar o XInput no quadro 4.449.

A consulta [GetUserDefaultUILanguage](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-getuserdefaultuilanguage) devolve o identificador de português do Brasil que o port já usa para a região do usuário.

### Resultado da versão 0.18.6

O [teste no Poco](build/managed/apk-0.18.6-test.json) reabriu o perfil na geração 600 e passou pela remoção de diretório. No quadro 4.450, o [diagnóstico](build/managed/apk-0.18.6-resources.log) registrou três chamadas de áudio sem `AkSoundEngine`, uma na inicialização do Wwise e duas ao ativar o sistema de som. Os erros de acesso a diretórios da cena 2 deixaram de ocorrer. A execução parou ao consultar o idioma de interface.

A camada virtual implementa [RemoveDirectoryW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-removedirectoryw) para pastas de perfil vazias. A operação preserva as raízes e diretórios com arquivos ou subpastas. [GetLongPathNameW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getlongpathnamew) consulta os nomes já existentes no ambiente virtual, que não tem apelidos 8.3.

### Resultado da versão 0.18.5

Na cena 2, o [perfil do Poco](build/managed/apk-0.18.5-resources.log) foi atualizado para as gerações 599 e 600. A [execução](build/managed/apk-0.18.5-test.json) parou na tentativa de chamar `RemoveDirectoryW` no quadro 4.430. O resultado ainda não confirma a existência de uma partida gravada.

A versão 0.18.5 permite criar os diretórios virtuais `C:\Games\Ori and the Will of The Wisps` e `C:\Games\Ori and the Will of The Wisps Trial`. Os dados ficam no perfil privado do aplicativo. Os [testes ARM64](build/boot/profile185.log) criaram dados independentes nas duas pastas, recuperaram ambos em uma nova instância e verificaram a rejeição de outros caminhos. A mudança não modifica os arquivos da Steam.

### Resultado da versão 0.18.4

O [registro da cena 2](build/managed/apk-0.18.4-resources.log) mostra que `Bootstrap.Awake` pediu a pasta com sufixo `Trial` e `PlayerInput.Awake` pediu a pasta sem sufixo. As duas tentativas receberam acesso negado no quadro 4.453. O teste foi interrompido depois da coleta.

A versão 0.18.4 normaliza separadores repetidos e finais em diretórios virtuais. Caminhos fora do perfil continuam sem acesso de gravação. O diagnóstico classifica recusas de acesso no sistema virtual.

### Resultado da versão 0.18.3

O [diagnóstico do Poco](build/managed/apk-0.18.3-resources.log) encontrou `UnauthorizedAccessException` em `Bootstrap.Awake` e `PlayerInput.Awake` no quadro 4.436. Logo depois, quatro rotinas de atualização passaram a lançar exceções de referência nula a cada quadro. A execução continuou até o teste ser interrompido. O último [registro da superfície](build/managed/apk-0.18.3-progress.log) ainda estava preto no quadro 6.300.

A versão 0.18.3 registra os identificadores de classe e método na chamada gerenciada que lança uma exceção. A análise das mensagens do motor só publica palavras-chave predefinidas.

### Resultado da versão 0.18.2

A execução superou o erro de rede no quadro 4.697 e as tentativas seguintes também retornaram. A [captura do Poco](build/managed/poco182.png) mostra o controle de toque, com a área de jogo preta. No [registro do aparelho](build/managed/device-runs/ori-progress-0.18.2-1797245860611-8858.json), os três comandos foram consumidos. Nenhuma amostra teve cor e nenhum áudio espontâneo foi recebido. O último [registro da superfície](build/managed/apk-0.18.2-progress.log) chegou a 8.200 quadros. A cena 2 continuou com quatro erros de referência nula por quadro. O teste foi encerrado manualmente.

A versão 0.18.2 inclui o terceiro contexto de tratamento de dados inválidos no carregamento da cena 2. Em caso de parada por falta de um contexto, o diagnóstico inspeciona os próximos pontos de recuperação antes de encerrar.

### Resultado da versão 0.18.1

O [registro do Poco](build/managed/apk-0.18.1-resources.log) mostrou a propagação do erro de conexão para `16383bf40` após a retomada em `16357b4d0`. O [teste](build/managed/apk-0.18.1-test.json) parou no quadro 4.687 após 977 retomadas. Ainda não havia aparecido o menu.

A versão 0.18.1 registra a função chamadora que recebeu a exceção do leitor. O teste da tabela ARM64 inclui os dois tratadores e os dois pontos de continuação dessa função.

### Resultado da versão 0.18.0

O [registro do Poco](build/managed/apk-0.18.0-resources.log) mostra a exceção no leitor e em seguida na função chamadora. Faltou o contexto da função `16357b4d0`. O [teste](build/managed/apk-0.18.0-test.json) parou no quadro 4.698 após 976 retomadas. Não houve solicitação de abertura de outra cena, falha de criação de shader ou imagem colorida.

A versão 0.18.0 permite que o leitor de dados do jogo trate a resposta de erro da conexão indisponível. A camada de compatibilidade não envia solicitações externas nem fornece respostas inventadas.

### Resultado da versão 0.17.9

O [teste no PC](build/boot/compat179.log) executou a verificação de inicialização que falhou no Poco e validou o encerramento de tarefas. No [teste no aparelho](build/managed/apk-0.17.9-test.json), o bloqueio anterior deu lugar a uma exceção ao analisar a mensagem de erro de resolução de nome da rede. No quadro 4.669, o [registro](build/managed/apk-0.17.9-resources.log) indicou a ausência do contexto para o tratador `1650ee1b0`. A execução criou 47.814 shaders sem registrar falhas e emitiu 472.459 chamadas de desenho. A imagem continuou preta.

Esta versão inicializa o [bloco de parâmetros de processo](https://learn.microsoft.com/en-us/windows/win32/api/winternl/ns-winternl-rtl_user_process_parameters) no [PEB](https://learn.microsoft.com/en-us/windows/win32/api/winternl/ns-winternl-peb) da camada de compatibilidade. As tarefas auxiliares veem o caminho e os argumentos virtuais do jogo. A versão também permite encerrar uma tarefa auxiliar com [ExitThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-exitthread) ou [FreeLibraryAndExitThread](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-freelibraryandexitthread).

### Resultado da versão 0.17.8

O [teste de alternância ARM64](build/boot/compat178.log) confirmou que a tarefa principal recupera o controle durante consultas repetidas ao relógio. No Poco, o último quadro medido foi o 4.705. A tarefa que iniciou em seguida encontrou um ponteiro nulo na consulta de parâmetros do processo. O Android registrou a [falha nativa](build/managed/apk-0.17.8-crash.log) na função `1611f954c`.

A versão 0.17.8 permite que outra tarefa execute quando uma tarefa auxiliar consulta `GetTickCount` ou `GetTickCount64` ao menos 64 vezes por pelo menos 2 ms sem alternância. O relógio continua usando o tempo real decorrido no Android. A medição de paradas permanece ativa.

### Resultado da versão 0.17.7

As [amostras do Poco](build/managed/stall177.log) registraram o quadro 4.696 sem avanço, a tarefa auxiliar 5 em execução e o mesmo contador de 101.413 trocas entre tarefas. Os endereços das instruções variaram em uma rotina de consulta de tempo. A única biblioteca mencionada pelo diagnóstico de ausência foi `steam_api64`. O tratador do próprio jogo recebeu a exceção. O teste não demonstrou que essa ausência seja a causa da tela preta. O processo foi encerrado depois da coleta.

A versão 0.17.7 registra até 24 amostras quando a contagem de quadros fica parada por pelo menos três segundos após o quadro 4.200. A amostragem ocorre no processo do próprio aplicativo e guarda posições relativas ao código do port. O utilitário [poco_stall.py](tools/poco_stall.py) resolve essas posições com a biblioteca ARM64 da mesma compilação.

### Resultado da versão 0.17.6

O [teste de consulta de módulos](build/boot/compat176.log) passou com os endereços do executável, do Unity e do módulo do jogo. A [execução no Poco](build/managed/apk-0.17.6-progress.log) não voltou a reportar a chamada ausente. O contador ficou parado no quadro 4.673 por mais de um minuto. A tarefa consumia CPU e o teste foi interrompido manualmente no aparelho.

A versão 0.17.6 implementa [GetModuleHandleExW](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulehandleexw) para consultar os módulos já mapeados pelo nome ou pelo endereço de uma instrução. A consulta não carrega DLLs externas.

### Resultado da versão 0.17.5

O [teste no Poco](build/managed/apk-0.17.5-test.json) passou pela consulta de proxy e chegou a `GetModuleHandleExW` no quadro 4.660. Um toque no direcional foi recebido e o perfil da geração 301 foi recuperado. O [registro de exceções](build/managed/apk-0.17.5-resources.log) mostra que o erro antes repetido na função `163b6b440` ocorreu uma vez. Outra função continuou recebendo exceções durante a cena 2. Nenhum novo arquivo de cena foi solicitado para abertura.

A versão 0.17.5 informa que o ambiente local não tem configurações de proxy do Internet Explorer e mantém a rede desativada. A implementação segue as referências da Microsoft para [consulta de proxy](https://learn.microsoft.com/en-us/windows/win32/api/winhttp/nf-winhttp-winhttpgetieproxyconfigforcurrentuser) e [resolução de nomes](https://learn.microsoft.com/en-us/windows/win32/api/ws2tcpip/nf-ws2tcpip-getaddrinfo). O diagnóstico agrupa exceções repetidas por tipo e local, sem registrar o conteúdo delas nesse contador.

### Resultado da versão 0.17.4

No [teste no Poco](build/managed/apk-0.17.4-test.json), a execução superou o laço no quadro 4.412 e parou no quadro 4.644 na consulta de proxy. Foram 47.814 shaders, 469.931 chamadas de desenho e nenhuma imagem diferente de preto. O Unity não pediu para abrir novos arquivos de cena. O [teste ARM64](build/boot/eh174.log) verificou o bloco de retorno. O perfil foi recuperado na geração 274. Os [testes de gravação](build/boot/profile174.log) e os [sete efeitos de som](build/boot/sound174.log) passaram no PC. A retomada de uma partida e o áudio espontâneo continuam pendentes.

A versão 0.17.4 corrige o ponto de retorno de uma exceção na cena 2. A tradução em ordem de endereços iniciava a função de retomada pela iteração anterior. A correção mantém os blocos e as decisões originais, entra no trecho de recuperação e limita o volume dos registros de exceções. A verificação em ARM64 confere a primeira leitura após a retomada.

### Resultado da versão 0.17.3

O [histórico do aparelho](build/managed/device-runs/ori-progress-0.17.3-1797240794159-4317.json) mostra que a execução permaneceu no quadro 4.412. O [registro de exceções](build/managed/apk-0.17.3-loop.log) confirmou a repetição do mesmo retorno. O teste foi interrompido manualmente.

A versão 0.17.3 registra um segundo tratador de exceções identificado no carregamento da cena 2. O teste da tabela ARM64 confere os endereços de entrada das funções e dos dois tratadores originais.

### Resultado da versão 0.17.2

O [teste de compatibilidade](build/boot/compat172.log) verificou os dois algoritmos com 30 casos, incluindo blocos de tamanhos diferentes e saídas com espaço insuficiente. No [teste no Poco](build/managed/apk-0.17.2-test.json), a execução passou por `CryptCreateHash`, retomou oito exceções e parou em `NullReferenceException` no quadro 4.412. O registro identificou um segundo tratador sem o contexto de execução necessário. O aparelho registrou três teclas e nenhuma imagem colorida ou amostra de áudio do jogo.

A versão 0.17.2 implementa as chamadas da CryptoAPI que o Unity usa para calcular SHA-1 e MD5. A implementação só calcula resumos de dados para compatibilidade com o jogo. Não armazena chaves.

### Resultado da versão 0.17.1

O [teste 0.17.1 no Poco](build/managed/apk-0.17.1-test.json) chegou à cena 2 e leu 75.191.054 bytes de `sharedassets1.assets.resS`. Não houve novos pedidos de abertura de cenas fora da lista. A execução passou pela criação de imagens que falhou na 0.17.0, retomou cinco exceções e parou em `CryptCreateHash` no quadro 4.444. A [amostragem de memória](build/managed/device-runs/ori-progress-0.17.1-1797239748809-23816.json) registrou pico de PSS de 2,14 GiB e 1,60 GiB de alocação Vulkan. A imagem permaneceu preta e o contador de áudio do jogo ficou em zero.

A [versão 0.17.1](build/Ori-Diagnostico-0.17.1.apk) limita a maior dimensão das texturas da lista de pré-carregamento da cena 304 a 512 pixels. O limite segue em 1.024 pixels para as outras 32 texturas já otimizadas das cenas 305 e 2. A estimativa em RGBA8 para o grupo da cena 304 passa de 548.405.128 para [137.363.336 bytes](build/managed/mip-selection-0171.json). A redução pode afetar a nitidez. As fontes de resolução única mantêm o tamanho original.

### Resultado da versão 0.17.0

O Poco [abriu o arquivo de texturas](build/managed/apk-0.17.0-assets.log) e chegou a `level2`. Após a última medição, no [quadro 4.429](build/managed/device-runs/ori-progress-0.17.0-1797239206465-18339.json), houve [uma falha no driver Mali](build/managed/apk-0.17.0-crash.log) durante a criação de uma imagem Vulkan. O pico amostrado de PSS foi de 2,55 GiB. O jogo ainda não havia produzido imagem colorida nem áudio espontâneo.

O [arquivo de texturas](build/boot/stage170.log) `sharedassets1.assets.resS` foi conferido no PC e no aparelho por SHA-256. O [inventário das cenas 305 e 2](build/managed/next-preloads-0170.json) verificou os intervalos de 214 texturas distintas desse arquivo. Não restaram arquivos de textura ausentes nas listas diretas analisadas. As referências de inicialização são contadas separadamente e a análise não cobre toda a campanha.

A [seleção para o celular](build/managed/mip-selection-0170.json) inclui 10 novas texturas com dimensão máxima de 2.048 pixels. Usar versões menores já presentes no arquivo limita a maior dimensão a 1.024 pixels e reduz os trechos comprimidos desse grupo de 42.642.416 para 10.660.848 bytes. A mudança pode reduzir a nitidez. Os dados originais permanecem intactos.

### Histórico da versão 0.16.9

A [instalação por USB](build/managed/apk-0.16.9-install.json) foi conferida com o [SHA-256 do APK](build/boot/test169.log). Os [testes no PC](build/boot/compat169.log) cobriram a nova conversão de identificadores, o toque e a leitura dos arquivos. A 0.16.9 foi instalada sem uma nova execução no aparelho. A 0.17.0 inclui as mesmas correções.

[Selecionar texturas 1.cmd](Selecionar%20texturas%201.cmd) destaca no Explorador o arquivo das 214 texturas. O script verifica o tamanho e a seleção sem copiar o arquivo.

A versão 0.16.9 implementa [StringFromGUID2](https://learn.microsoft.com/en-us/windows/win32/api/combaseapi/nf-combaseapi-stringfromguid2). O código converte o identificador de 16 bytes para UTF-16 entre chaves, inclui o terminador e verifica a capacidade do destino antes de gravar.

### Resultado da versão 0.16.8

No [teste 0.16.8](build/managed/apk-0.16.8-test.json), o Poco leu os quatro arquivos novos e avançou até `level2`. O [registro de execução](build/managed/apk-0.16.8-resources.log) mostra a retomada no tratador original da exceção que bloqueou a versão 0.16.6. A execução prosseguiu após cinco exceções no total e parou em `StringFromGUID2` no quadro 4.375. O [relatório do aparelho](build/managed/device-runs/ori-progress-0.16.8-1797216939931-5920.json) registrou pico de 2,52 GiB de PSS, uma tecla recebida, perfil da geração 137 até a 165 e nenhuma imagem colorida ou amostra de áudio espontânea do jogo.

O [único pedido de abertura fora da lista atual de cenas](build/managed/apk-0.16.8-requests.json) foi `sharedassets1.assets.resS` (1.286.896.012 bytes). O arquivo de metadados `sharedassets1.assets` já está no aparelho.

A versão 0.16.8 usa os quatro [arquivos verificados por USB](build/boot/stage168.log) e passa a acompanhar a permanência e a saída do ponteiro na área de jogo. O [inventário atualizado](build/managed/next-preloads-0168.json) localizou 20.727 objetos referenciados na cena 305 e 11.424 na cena 2, além de 228 e 751 referências de inicialização contadas separadamente. Os dados de 214 texturas distintas ficam em `sharedassets1.assets.resS`. As duas listas têm referências em comum.

### Resultado da versão 0.16.7

O [teste no Poco](build/managed/apk-0.16.7-test.json) reabriu o perfil na geração 118 e parou no quadro 686 em `TrackMouseEvent` durante o carregamento da cena 307. A execução terminou antes de poder exercitar o tratamento de exceções da cena 2.

A versão 0.16.7 registra a entrada do tratador de exceções usado durante a abertura da cena 2. O [teste da biblioteca ARM64](build/boot/exception167.log) conferiu as nove entradas na tabela de funções e a ligação ao tratador original. O app não fornece nem simula a biblioteca da Steam.

### Resultado da versão 0.16.6

O [teste 0.16.6 no aparelho](build/managed/apk-0.16.6-test.json) abriu `level2` e parou no quadro 4.392. O [registro do tratamento de exceções](build/managed/apk-0.16.6-resources.log) identificou um tratador traduzido para `DllNotFoundException` sem o contexto nativo necessário para retomar a execução. O perfil local foi reaberto na geração 91 e chegou à 118. O Unity produziu 47.814 shaders sem falhas indicadas. As imagens amostradas ainda estavam pretas e não houve áudio espontâneo do jogo.

| Medição no Poco | [0.16.5](build/managed/device-runs/ori-progress-0.16.5-1797215072452-24790.json) | [0.16.6](build/managed/device-runs/ori-progress-0.16.6-1797215825852-30407.json) |
|---|---:|---:|
| Pico amostrado de PSS do processo | 2,96 GiB | 2,08 GiB |
| Pico de memória alocada pelo Vulkan | 2,48 GiB | 1,63 GiB |
| Bytes lidos de `resources.assets.resS` | 358.582.902 | 165.382.774 |

Os dois testes usaram os mesmos arquivos de cena e pararam na consulta à mesma biblioteca. Os picos representam o carregamento até esse ponto. O consumo durante uma partida segue desconhecido.

A [otimização para as cenas 305 e 2](build/managed/mip-selection-0166.json) seleciona níveis menores de 22 texturas adicionais com várias resoluções. Os trechos correspondentes passaram de 214.259.776 para 21.059.648 bytes. Texturas com uma única resolução continuam com o tamanho original. A versão 0.16.6 inclui diagnóstico do tratamento de exceções pelo jogo em `OriUnwind`. O perfil fica na área privada do aplicativo.

### Resultado da versão 0.16.5

O [teste no Poco](build/managed/apk-0.16.5-test.json) leu os seis arquivos adicionais. Passou pelo erro de entrada de texto, abriu `level2` e leu 138.592 bytes desse arquivo. A execução parou no quadro 4.383 em `DllNotFoundException` ao carregar `steam_api64`. As amostras de tela permaneceram pretas. Foram criados 47.814 shaders sem falhas reportadas. O perfil foi reaberto na geração 64 e chegou à 91. Não houve áudio espontâneo do jogo.

Os [picos de memória do processo](build/managed/device-runs/ori-progress-0.16.5-1797215072452-24790.json) após cada pedido foram 1.300 MiB na cena 304, 2.393 MiB na 305 e 3.026 MiB na 2. Cada medição cobre apenas o intervalo amostrado desde o pedido até a próxima transição ou o fim da execução.

O [inventário das cenas 305 e 2](build/managed/next-preloads.json) encontrou 388 e 955 referências a `sharedassets1.assets`, respectivamente. O [registro da execução](build/managed/apk-0.16.5-requests.json) identificou pedidos de abertura dos arquivos `sharedassets41.assets.resS`, `sharedassets68.assets.resS` e `sharedassets302.assets.resS`. [Selecionar arquivos 305.cmd](Selecionar%20arquivos%20305.cmd) seleciona os quatro no Explorador para envio. Esses dados não incluem a biblioteca da Steam.

A versão 0.16.5 atende à consulta de composição de texto do Unity com o controle virtual ativo e sem teclado de composição. A [seleção de texturas](build/managed/mip-selection-0165.json) agora cobre as 102 texturas da cena 304. A versão reduz 101 delas para no máximo 1.024 pixels por lado e preserva uma que já era menor. Os trechos comprimidos selecionados somam 91.970.704 bytes de um total de 1.449.876.624. O Android mantém as alterações de metadados em páginas privadas durante as releituras do pacote.

### Histórico da versão 0.16.4

No [teste 0.16.4](build/managed/apk-0.16.4-test.json), o Poco chegou à cena 305 e parou no quadro 4.280 em `ImmGetCompositionStringW`. Foram criados 47.736 shaders sem falhas reportadas. O [pico de PSS](build/managed/device-runs/ori-progress-0.16.4-1797214383155-19437.json) foi de 1.583.253 KiB, ante 3.024.721 KiB na versão 0.16.2. Os seis arquivos externos ainda estavam ausentes nos dois testes. A imagem continuou preta. O perfil local foi reaberto na geração 45 e chegou à 64.

O APK 0.16.4 aplica o limite de 1.024 pixels às 26 texturas disponíveis da lista de pré-carregamento da cena 304. O app usa níveis de detalhe menores já existentes nos dados enviados. Os tamanhos e deslocamentos mudam apenas na cópia privada dos metadados em memória, que volta a ser somente leitura antes de iniciar o Unity. Os arquivos do PC e do celular permanecem inalterados. O [teste ARM64](build/boot/miptests164.log) verificou 156 campos, rejeitou metadados divergentes e confirmou a integridade dos originais. Para esse grupo, a [soma dos trechos de textura](build/managed/mip-selection-0164.json) passou de 283.814.984 para 18.525.256 bytes. O limite pode reduzir a nitidez das imagens.

O [perfil da 0.16.3](build/managed/apk-0.16.3-17863-profile.json) foi reaberto na geração 26, igual à última gravação na 0.16.2. O teste da 0.16.3 terminou antes de chegar à cena 305. O [registro da falha](build/managed/apk-0.16.3-crash.log) mostra uma falha nativa no driver Mali durante a criação de um buffer de textura, após o quadro 4.230.

### Histórico da versão 0.16.3

O [APK 0.16.3](build/Ori-Diagnostico-0.16.3.apk) passou pela [verificação de assinatura e das bibliotecas ARM64](build/boot/test163.log). A camada de compatibilidade atende pedidos temporários de números aleatórios feitos na cena 305. O [teste da rotina ARM64](build/boot/compat163.log) cobriu obtenção do contexto, limites, preenchimento e liberação. Nenhuma chave persistente é criada.

A [versão 0.16.2 no Poco](build/managed/apk-0.16.2-test.json) carregou a cena 304, chegou ao pedido da 305 e parou no quadro 4.317 em `CryptAcquireContextW`. Foram criados 47.736 shaders sem falhas reportadas. A imagem ainda estava preta. O [relatório de memória](build/managed/device-runs/ori-progress-0.16.2-1797213214410-10705.json) registrou pico PSS de aproximadamente 2,88 GiB e 2,14 GiB de memória Vulkan em uso no trecho da cena 304. O teste detectou um comando de direção e 26 gravações de perfil. Os [sete efeitos de diagnóstico](build/managed/apk-0.16.2-resources.log) foram entregues à saída de áudio. O contador de áudio enviado espontaneamente pelo jogo permaneceu em zero. Ainda falta confirmar o menu, a resposta do personagem e a retomada de uma partida salva.

Conecte o Poco por USB, autorize o computador, mantenha a tela desbloqueada e execute [Testar no Poco.cmd](Testar%20no%20Poco.cmd). O script usa atualização no lugar. **Não desinstale o app nem limpe os dados**, pois isso apaga o perfil local. A janela em primeiro plano mantém a tela ligada sem alterar o tempo de bloqueio do Android. O teste fora da tela, com o telefone bloqueado, não acessa o perfil persistente nem a saída de áudio.

1. Acompanhe o carregamento da cena 304, a memória e a imagem. A 0.15.1 foi encerrada por falta de memória perto do quadro 4.260. Passar desse quadro ou detectar cor ainda exige verificar a imagem na tela.
2. Confira o menu, inicie uma partida e teste andar, saltar, mudar de direção e soltar os botões. Verifique o comportamento ao trocar de área.
3. Toque em **Som** durante a execução em primeiro plano. Espere o aviso e toque novamente para passar ao próximo dos sete efeitos. Se aparecer “Clique de teste”, a cópia para diagnóstico está ausente ou não passou na validação. Confira também se o jogo aciona os sons sozinho durante a partida.
4. Ao chegar a um ponto de salvamento, espere o jogo concluir a gravação e anote a posição. Encerre, abra de novo e selecione **Continuar**. Confirme o local e o progresso. Repita depois de reiniciar o telefone.

### Memória e arquivos da cena 304

A [saída por falta de memória da versão 0.15.1](build/managed/apk-0.15.1-exit.log) ocorreu depois do pedido da cena 304. O [último registro da 0.15.2](build/managed/apk-0.15.2-progress.log) parou no quadro 2.271. Na execução da versão 0.16.2, o Poco passou do quadro 4.260 e pediu a próxima cena.

A 0.16.2 verifica o tamanho da região mapeada do pacote de 253 arquivos. A versão anterior verificava cada arquivo interno, todos menores que 128 MiB. Na simulação de leitura de 74 blocos distintos, a janela manteve os 16 mais recentes. Os pedidos de liberação passaram de [zero](build/boot/memory_before162.log) para [58](build/boot/compat162.log). O teste também releu um bloco antigo. O efeito na RAM depende do Android. O relatório USB agora separa os picos de memória medidos após o pedido da cena 304 e acompanha variações de pelo menos 32 MiB mesmo quando o quadro fica parado.

A [conferência de pré-carregamento](build/managed/preloads-0162.json) encontrou os 102 registros de textura da cena 304 e 4.245 objetos da cena 307. O teste classificou 18 referências de inicialização pelo nome do arquivo, sem abrir os dados desses objetos. O relatório cobre as listas de pré-carregamento e não garante que todas as dependências da campanha estejam presentes.

O [inventário atualizado](build/managed/preloads-0165.json) validou o tamanho e a origem dos dados das 102 texturas. Os [seis arquivos adicionais](build/boot/stage165.log) fornecidos pelo usuário foram conferidos por SHA-256 no PC e no Poco. São os arquivos `sharedassets<N>.assets.resS` de números 2, 5, 8, 19, 35 e 51. O arquivo de efeitos sonoros tem outro nome, `sharedassets2.resource`.

As texturas ocupam cerca de 1,35 GiB nos formatos BC7 e DXT1. O [cálculo pelos níveis de detalhe](build/boot/preloads162.log) estima o espaço em RGBA8 caso as 102 texturas fiquem simultaneamente descompactadas com os níveis restantes. O APK 0.16.2 manteve as dimensões originais. A 0.16.4 reduz as 26 texturas disponíveis. Os valores abaixo excluem shaders, buffers e o restante do jogo. O uso real de memória no Poco ainda precisa ser medido.

| Limite da maior dimensão | Texturas reduzidas | Espaço hipotético em RGBA8 |
| --- | ---: | ---: |
| 4.096 pixels, original | 0 | 8,01 GiB |
| 2.048 pixels | 98 | 2,04 GiB |
| 1.024 pixels | 101 | 523 MiB |

### Perfil local

A camada Win64 guarda arquivos, diretórios e preferências de usuário em `files/ori-profile-v1` na área privada do app. Há espaço para até 48 arquivos virtuais de 2 MiB cada. O perfil é separado dos saves da Steam e não há sincronização. Ao gravar, o app valida os dados com CRC32 e alterna entre `profile-a.bin` e `profile-b.bin`, com arquivo temporário, sincronização e renomeação. Se uma cópia falhar na validação, a outra pode ser recuperada. Se ambas estiverem danificadas, o app interrompe a abertura para preservá-las.

O [teste de perfil em ARM64](build/boot/finalprofile162.log) usou dados de teste em disco no PC. Cobriu reinicialização, gravação parcial, falha de sincronização, falta de espaço simulada e recuperação da versão anterior. O teste de carga encheu os 48 espaços e recuperou um arquivo de 2 MiB após reiniciar. Uma substituição que falha por gravação, sincronização ou excesso de tamanho preserva os dados anteriores quando outro arquivo é salvo. O contador `profile_generation` inclui alterações de preferências. Quando há uma sessão anterior registrada, o teste USB compara a geração lida na abertura com a última medição do aparelho. Ele salva o resultado em `build/managed/apk-<versão>-<pid>-profile.json`. Se a geração voltou atrás, confira o progresso antes de gravar novamente. O progresso de uma partida real ainda depende do teste no Poco.

### Saída de áudio

O port usa a saída WinMM para enviar PCM ao [AAudio do Android](https://developer.android.com/ndk/guides/audio/aaudio/aaudio) em estéreo a 48 kHz. A versão 0.16.2 reconhece o arquivo original `sharedassets2.resource` de 54.624 bytes. A camada ARM64 [leu os sete trechos em ordem inversa](build/boot/compat162.log) e conferiu os bytes com o original. A [lista de efeitos](build/managed/effects-0161.json) indica as posições, os canais e o número de amostras.

No PC, [os testes em ARM64](build/boot/sound162.log) enviaram os efeitos decodificados pela interface WinMM para uma saída AAudio simulada. Também testaram a reprodução manual e a recuperação após desconexão da saída. O script USB verifica o SHA-256 e transfere o original e uma cópia PCM de teste de 998.100 bytes separadamente. Nenhum deles fica dentro do APK.

O botão **Som** percorre um ricochete, um golpe de chicote, dois passos na areia e três impactos. Esse teste só toca quando solicitado e usa um terço da amplitude, sem alterar o volume do aparelho. Os testes manuais não entram em `audio_frames`. Esse contador mede quadros PCM recebidos do jogo, que podem incluir silêncio. A reprodução espontânea pelo jogo ainda precisa ser testada no Poco. A integração Wwise e a trilha continuam pendentes.

Outros testes no PC cobriram [entradas externas](build/boot/inputs162.log), [compatibilidade Win64](build/boot/compat162.log), [controles](build/boot/touch162.log), [JNI e contadores](build/boot/jni162.log), [telemetria USB simulada](build/boot/poco162.log), [texturas BC7](build/boot/bc7160.log), [memória](build/boot/pool160.log) e [cache de shaders](build/boot/shader160.log).

## Histórico da versão 0.15.5

O [APK 0.15.5](build/Ori-Diagnostico-0.15.5.apk) tem 435.475.206 bytes. A [verificação local](build/boot/test155.log) conferiu a assinatura, o manifesto, o código Java empacotado e as bibliotecas ARM64. A [última instalação confirmada no Poco](build/managed/apk-0.15.2-install.json) continua na 0.15.2. Não houve execução da 0.15.5 no aparelho.

Para testar, conecte o Poco por USB, deixe a tela desbloqueada e execute [Testar no Poco.cmd](Testar%20no%20Poco.cmd). O teste recupera os registros anteriores disponíveis, verifica os arquivos e abre a versão atual. A janela de jogo mantém a tela ligada em primeiro plano, sem mudar a configuração de bloqueio do celular. Com a tela bloqueada o teste usa uma superfície separada e não permite avaliar os controles.

1. Acompanhe o quadro, a cena e a memória no terminal do PC. Na 0.15.1, o último registro antes do encerramento por falta de memória foi o quadro 4.260 durante o carregamento da cena 304. O número do quadro pode variar entre execuções.
2. Confira se aparece um menu legível, se as opções respondem e se uma partida inicia. A detecção de cor considera apenas a superfície do Unity. Ela não comprova que o menu apareceu.
3. Mantenha uma direção pressionada e toque em **Espaço** com outro dedo. Confirme visualmente movimento, salto, mudança de direção e parada ao soltar. A contagem de teclas registra o consumo de eventos pela camada de compatibilidade. A resposta do personagem precisa ser verificada na tela.

### Controles em tela horizontal

A imagem mantém a proporção 16∶9. O botão **−** esconde os controles, e **+** os exibe de novo. Use o botão ao lado para alternar as direções entre setas e WASD. Toque na imagem fora dos botões para clicar. Há teclas para Enter, Esc, Tab, Espaço, Shift, Ctrl, E e Q. O mapeamento é provisório. Teclados e controles físicos compatíveis com eventos Android também podem enviar teclas.

Na 0.15.5, o perfil em memória era temporário, com até 16 arquivos de 1 MiB cada e áudio desativado. A 0.16.0 substituiu esse comportamento.

### Resultados no computador

| Teste | Resultado e limites |
| --- | --- |
| [Texturas BC7](build/boot/bc7155.log) | 4.103 blocos sintéticos processados pelo caminho rápido e dois pelo caminho de referência, com saída RGBA idêntica. Uma amostra com os oito modos usou 12.881 instruções ARM64, ante 57.835 na referência. A medição não estima FPS nem tempo total. |
| [GameAssembly](build/managed/assembly-mobile/report.json) | Sete módulos selecionados pelo perfil do Poco passaram de 90.885.008 para 31.528.504 bytes, preservando 672 símbolos exportados. |
| [Toque](build/boot/touch155.log) e [Android](build/boot/jni155.log) | Eventos simulados em quatro dimensões de tela, troca de direção, dois dedos, perda de foco, interface JNI e coleta sem bloquear o renderizador após detectar cor. |
| [Compatibilidade ARM64](build/boot/compat155.log) | Teclas simultâneas, fila sob carga, perfil temporário, listagem dos 253 arquivos do pacote e proteção de leitura das cenas. |
| [Memória](build/boot/heap155.log) e [cache de shaders](build/boot/shader155.log) | Expansão e redução de blocos, reaproveitamento de espaço e recuperação de falhas temporárias na gravação do cache privado. O uso de RAM real depende do aparelho. |
| [Direct3D 11](build/boot/bridge155.log) e [Vulkan](build/boot/pool155.log) | Testes sintéticos da passagem de argumentos para 258 métodos e devolução de blocos livres. O driver Mali não é executado no PC. |
| [Coleta por USB](build/boot/poco155.log) | Reconexão simulada, registros parciais e versões anteriores. Na 0.15.5, os campos adicionais são `bc7_blocks` e `keys_consumed`. |

A rotina de texturas usa [bcdec de Sergii Kudlai](https://github.com/iOrange/bcdec/tree/80859ed3b7afb1c527a2a99d70c61457bea72d0c), com a [licença](android/third_party/bcdec/LICENSE) incluída no APK. Se o formato de memória for incompatível, a rotina original continua disponível. Em arquivos de cena de pelo menos 128 MiB, o Android recebe sugestões para descartar páginas de leitura fora dos 16 trechos recentes de 4 MiB. O sistema decide quanto espaço liberar.

A [conferência de nomes em level2.zip](build/managed/scene-refs-155.json) encontrou referências diretas disponíveis para `level304`, `level305` e `sharedassets304.assets`. O arquivo `level2` menciona `sharedassets1.assets`, que está fora do material enviado. O registro da 0.15.1 não mostra abertura desse arquivo. Essa conferência não verifica dependências indiretas. O teste por USB informa as tentativas de abertura fora da lista de arquivos fornecidos.

## Histórico da versão 0.15.4

O [APK 0.15.4](build/Ori-Diagnostico-0.15.4.apk) está pronto no computador. O Poco estava desconectado durante a compilação. A última instalação verificada no aparelho é a [0.15.2](build/managed/apk-0.15.2-install.json).

Com o Poco conectado, [Testar no Poco.cmd](Testar%20no%20Poco.cmd) tenta recuperar o histórico disponível antes da atualização. O objetivo do próximo teste é passar da transição para a cena 304, onde o Android encerrou a 0.15.1 por falta de memória. A partir do quadro 4.248, a janela do app coleta amostras a cada quatro quadros até o 4.300. Ainda é preciso confirmar o menu, uma cena de jogo e a resposta aos controles no aparelho.

| Medição no PC | Resultado |
| --- | --- |
| [Módulos recompilados do Unity](build/managed/unity-mobile/report.json) | 636 módulos e 60.964 símbolos exportados preservados |
| Código intermediário do Unity | 477.023.344 bytes antes da otimização e 108.085.576 depois |
| Tamanho do APK | 525.193.919 bytes na 0.15.3 e 436.716.223 na 0.15.4 |
| [Verificação do pacote](build/boot/test154.log) | Assinatura e bibliotecas ARM64 conferidas |
| [Testes da interface nativa](build/boot/jni154.log) | 13 funções JNI, contadores e amostragem verificados |
| [Camada de compatibilidade](build/boot/compat154.log) | Testes ARM64 concluídos com os módulos otimizados |

O alocador Vulkan conserva no máximo um bloco totalmente livre por tipo de memória. O [teste com blocos simulados](build/boot/pool154.log) verificou que o alocador preserva blocos parcialmente ocupados. Também passaram os testes da [ponte Direct3D](build/boot/bridge154.log), do [cache de shaders](build/boot/shader154.log) e da [recuperação dos relatórios](build/boot/poco154.log). A economia de RAM e a velocidade da nova versão no Poco aguardam medição.

O registro da 0.15.4 inclui memória reservada e usada pelo Vulkan, pico, total devolvido, espaço usado pelo cache de shaders, último nível solicitado e leituras acumuladas de cena. O relatório distingue amostras coloridas de jogabilidade confirmada. Os valores de memória do processo e da GPU podem se sobrepor. Não os some para estimar o consumo total.

## Histórico da versão 0.15.3

O [APK 0.15.3](build/Ori-Diagnostico-0.15.3.apk) foi preservado para comparação. A [assinatura e as bibliotecas ARM64](build/boot/test153.log), a [compatibilidade ARM64](build/boot/compat153.log), o [cache de shaders com E/S simulada](build/boot/spirv152.log) e a [reconexão simulada](build/boot/reconnect153.log) passaram nos testes locais.

A versão [0.15.2 instalada no Poco](build/managed/apk-0.15.2-install.json) registrou [2.271 quadros e 28.581 shaders](build/managed/apk-0.15.2-progress.log) antes da desconexão USB. Até esse ponto nenhuma captura detectou cor. As [medições de memória](build/managed/memory152.log) terminaram antes da transição para a cena 304. Falta testar se o novo uso de armazenamento evita a parada nessa transição.

A 0.15.3 acrescenta quatro módulos ARM64 otimizados e grava uma linha de métricas aproximadamente a cada quatro segundos durante a execução em primeiro plano. O registro contém tempo decorrido, quadros, shaders, memória PSS em KiB, quantidade de amostras coloridas na última captura válida e indicação de fim do diagnóstico. O valor -1 indica ausência de captura válida. Cada execução grava no máximo 3.600 linhas. Não inclui imagens ou áudio.

Ao reconectar, [Testar no Poco.cmd](Testar%20no%20Poco.cmd) tenta recuperar os dados da sessão anterior antes de atualizar o APK. Para recuperar apenas as medições, execute `.local\venv\Scripts\python.exe tools/poco_progress.py`. O script procura os relatórios na pasta do aplicativo e salva os dados disponíveis em `build/managed/device-runs`. Os registros da 0.15.2 dependem do histórico que o Android ainda conservar.

## Histórico da versão 0.15.2

O Unity pode usar até 2 GiB de armazenamento temporário como apoio para o heap. O DXVK pode guardar até 1 GiB de shaders compilados em outro arquivo temporário, com verificação dos dados antes de liberar os buffers da RAM. O aplicativo só configura os dois caches com mais de 8 GiB livres. Os arquivos são privados e não ficam salvos após o encerramento do processo. O teste [de descarte no Poco](build/boot/arena152.log) usou 64 MiB de dados sintéticos. A versão também reduz o tamanho dos blocos de alocação do Vulkan de 128 para 32 MiB e dos buffers temporários de 32 para 8 MiB.

## Histórico da versão 0.15.1

O [teste em primeiro plano](build/managed/apk-0.15.1-progress.log) atingiu o quadro 4.260, com 47.736 shaders. As imagens amostradas ainda ficaram pretas. O [registro de arquivos](build/managed/apk-0.15.1-assets.log) mostra a abertura de `level304` e `resources.assets.resS`. O [Android encerrou o aplicativo por falta de memória](build/managed/apk-0.15.1-exit.log) com PSS de 4,4 GB e RSS de 3,6 GB.

As capturas bem-sucedidas dos quadros 100 e 4.200 permitem comparar o tempo de preparação gráfica no mesmo aparelho. O intervalo caiu de 330,7 segundos na 0.15.0 para 198,5 segundos na 0.15.1, uma redução de 40%. Esse intervalo antecede o menu e não mede o desempenho durante a partida.

No [teste da versão 0.15.0 em primeiro plano](build/managed/apk-0.15.0-progress.log), o último registro indicou 4.258 quadros e 47.736 shaders. As amostras válidas não detectaram cor. A [falha nativa](build/managed/crash-0.15.0.log) ocorreu na thread de renderização da interface do Android, na biblioteca da Mali durante uma chamada EGL do HWUI. A versão 0.15.1 usa desenho por software para a interface Android. A superfície do Unity continua usando Vulkan.

| Alteração | Medição no PC |
| --- | --- |
| Recompilação de dez módulos com maior atividade observada | Os [objetos ARM64](build/managed/unity-opt/metrics.json) passaram de 9.001.760 para 2.055.880 bytes. A compilação manteve os símbolos exportados. |
| Conversão de argumentos para o Direct3D | O [teste de 258 métodos com objetos simulados](build/boot/dx151.log) contabilizou 47.157 instruções até a entrada da função gráfica. A referência anterior tinha 52.530. |
| Reutilização de páginas de memória | O [teste de memória](build/boot/heap151.log) verificou páginas de 4 e 16 KiB e o tratamento de falhas do descarte com 16 casos simulados. |

Os [testes da camada de compatibilidade](build/boot/compat151.log) passaram com o código otimizado. Os testes isolados medem as rotinas de compatibilidade.

Para reproduzir a compilação a partir dos objetos e fontes já disponíveis no projeto, execute no PowerShell a partir desta pasta.

~~~powershell
$env:ORI_COVERAGE='1'
.local\venv\Scripts\python.exe tools/mobile_unity.py
.local\venv\Scripts\python.exe tools/mobile_assembly.py
.local\venv\Scripts\python.exe tools/dx_android.py --trial
.local\venv\Scripts\python.exe tools/apk.py --managed --mobile --profiled
.local\venv\Scripts\python.exe tools/test_compat.py --managed --mobile
.local\venv\Scripts\python.exe tools/test_managed.py --check
~~~

## Resultado da versão 0.15.0

O [teste prolongado no Poco](build/managed/extended15.log) abriu todos os 253 arquivos de `sharedassets140.zip`, passou pelo `level307` e abriu `level304`, `sharedassets304.assets` e `resources.assets.resS`. No quadro 4.260, o teste registrou 47.736 shaders criados e 430.590 chamadas de desenho. As 4.257 imagens recebidas até esse ponto tinham amostras pretas. A execução de terminal terminou pelo limite de 640 segundos.

A versão permite até 4.096 eventos de sincronização e 512 arquivos abertos ao mesmo tempo. O heap usa uma reserva virtual de até 4 GiB e devolve páginas de blocos grandes ao Android. O carregador reutiliza identificadores liberados de objetos gráficos. Os [testes ARM64](build/boot/compat15.log) verificaram leitura simultânea dos 253 arquivos, limites de acesso, reutilização de memória e 1.152 eventos.

O script [scene_bundle.py](tools/scene_bundle.py) confere o ZIP e monta `shared307.bin` com os bytes originais em ordem numérica. O aplicativo usa o [índice](android/shared307.inc) para ler cada trecho. Os quatro arquivos de `level2.zip` são verificados individualmente na pasta da instalação. Cada arquivo transferido passa por verificação SHA-256 no Poco.

## Histórico da versão 0.14.0

O [teste do APK instalado](build/managed/apk-0.14.0-offscreen.json) usou as classes Java e as bibliotecas ARM64 da instalação, com uma superfície ImageReader de 1280 × 720. O telefone estava bloqueado. A janela do aplicativo, o menu e os controles dentro do jogo ainda precisam de validação.

O [teste de terminal](build/managed/scene-0.14.0.log) e o APK contabilizaram 5.123 shaders criados sem falhas e 126 apresentações. Foram 12.834 chamadas de desenho no terminal e 12.835 no último teste do APK. As amostras ficaram pretas. O diagnóstico encerra 120 quadros após detectar a ausência da cena. No [teste mais longo](build/managed/long-run-0.14.0.log), o terminal registrou 1.340 apresentações e 135.677 chamadas de desenho sem detectar cor na imagem.

| Arquivo em `oriwotw_Data` | Resultado no Poco |
| --- | --- |
| `level0` | Lido |
| `sharedassets0.assets` | Lido |
| `globalgamemanagers.assets.resS` | Lido |
| `sharedassets0.assets.resS` | Lidos os 25.402.716 bytes |
| `resources.assets` | Lidos 867.328 bytes |
| `resources.assets.resS` | Transferido e verificado. O Unity consultou o arquivo sem ler dados nesta execução |
| `level307` | Solicitado e ausente |
| `sharedassets307.assets` | Solicitado e ausente |

O ambiente de compatibilidade expõe quatro processadores lógicos ao Unity e agenda as tarefas de forma cooperativa. O Direct3D 11 passou a consultar o estado de profundidade e estêncil do dispositivo. A reserva de memória virtual passou a aceitar o pedido de aproximadamente 910 MiB do carregador. A [bateria de testes ARM64](build/boot/compat14.log) também verificou a fila de toques, o mapeamento para o botão esquerdo do mouse e o acesso somente para leitura aos arquivos de cena.

## Repetir o teste

Com o Poco conectado por USB e autorizado, [Testar no Poco.cmd](Testar%20no%20Poco.cmd) confere a assinatura e as bibliotecas do [APK de diagnóstico](build/Ori-Diagnostico-0.17.3.apk), verifica os oito arquivos de inicialização já presentes e transfere apenas os arquivos fornecidos que estiverem faltando. Arquivos divergentes interrompem a verificação. O comando atualiza o aplicativo se necessário. Com a tela desbloqueada ele abre o app e usa PixelCopy. Com a tela bloqueada ele usa uma superfície separada e preserva o bloqueio do Android.

No Android, **Selecionar arquivos** aceita documentos da instalação Steam 5845748. O aplicativo valida o SHA-256 em blocos e mapeia os dados da cena somente para leitura. Após uma execução, use o comando do computador para reiniciar o processo com a seleção atual. O aplicativo mantém a tela ligada durante o teste em primeiro plano e preserva o tempo de espera do aparelho.

O comando informa falhas de inicialização ou de imagem. Se o app continuar aberto após 30 minutos, a coleta termina e a jogabilidade fica pendente de confirmação. Os arquivos de cena ficam fora do APK. O perfil é persistente em primeiro plano, e a saída de áudio tem um teste separado. Mantenha os artefatos locais, a chave em `.local` e os arquivos da instalação em uso privado.

## Histórico da versão 0.13.1

A versão [0.13.0](build/managed/apk-0.13.0-test.json) parava em `ArgumentNullException`. A [versão 0.13.1](build/managed/apk-0.13.1-test.json) executou cinco tratadores de exceção e detectou a busca recursiva por `resources.assets`. Após a transferência dos três arquivos adicionais, o [teste inicial](build/managed/apk-0.13.1-scene6-test.json) parou no limite de trocas entre tarefas.

## Histórico da versão 0.12.0

Sem a primeira cena, o [teste de terminal](build/managed/phone-start.log) registrou 4.706 shaders e uma superfície de 1280 × 720. Após 120 apresentações sem desenho e sem `level0`, o diagnóstico interrompia a execução.

## Histórico da versão 0.11.0

A versão 0.11.0 usava uma segunda superfície com três faixas de cor para verificar a apresentação pelo Vulkan. Os oito arquivos externos conferidos permanecem na pasta do aplicativo e são mantidos durante a atualização.

## Evidências das etapas anteriores

O [teste do PC](build/coverage/unity-stop.json) e o [teste no Poco](build/coverage/unity-phone.json) coincidem nas 83.225 chamadas indiretas até a primeira solicitação DXGI. A seguir, o teste no Android usa o DXVK Native para criar a fábrica DXGI e enumerar o adaptador Mali. O Unity solicita os níveis 11.1, 11.0, 10.1 e 10.0. O dispositivo e o contexto foram criados na primeira tentativa com nível 11.0 e HRESULT zero. O [resultado instalado](build/coverage/apk-0.11.0-test.json) confirma 79 objetos gráficos e dez shaders sem falhas de criação. A execução parou em 0x162093320 ao chamar 0x164c721c0. A primeira imagem da cena segue pendente.

O [arquivo de configuração](build/coverage/renderer.json) lista apenas Direct3D 11, identificado pelo valor 2 na [enumeração do Unity](https://github.com/Unity-Technologies/UnityCsReference/blob/master/Runtime/Export/Graphics/GraphicsEnums.cs). O teste de três cores usa um conjunto limitado de recursos e não prova compatibilidade com as cenas. A [consulta ao driver](build/boot/poco-vulkan.json) mostra, entre outras limitações, a ausência de suporte a texturas BC. A integração das interfaces DXGI e D3D11 continua parcial. O teste do aparelho confirmou que o Unity iniciou o renderizador, mas faltam verificar a apresentação de cenas e os controles por toque.

Na versão 0.12.0 a tela permanece ligada durante a execução do teste. Ao terminar ou ir para o segundo plano, o aplicativo volta a respeitar o tempo de espera do Android.

| Etapa | Onde foi testada | Resultado |
| --- | --- | --- |
| [0.4.0](build/boot/apk-0.4.0-test.json) | APK no Poco | 13.562 chamadas indiretas concluídas em UnityMain. Duas apresentações do teste gráfico verificadas, incluindo retorno do segundo plano. [Captura](build/boot/surface-04.png) |
| [0.5.0](build/boot/unity-phone-050.json) | Terminal ARM64 no Poco | 14.503 retornos na mesma ordem do PC e leitura dos 163 bytes de `boot.config`. A parada ocorreu em `GetThreadDesktop`. O APK dessa etapa não foi instalado. |
| [0.6.0](build/boot/ready-0.6.0.json) | PC, sem teste físico | Duas execuções coincidiram nas 67.065 chamadas indiretas do Unity, nos 11.572 retornos de registro de chamadas internas e na parada em `0x1622e331c` após iniciar o IL2CPP. |
| [0.7.0](build/boot/apk-0.7.0-test.json) | PC, terminal e APK no Poco | O IL2CPP mapeou `global-metadata.dat`. A GameAssembly completou 51.811 chamadas indiretas. A execução chegou a `ws2_32.dll!#115` em `0x162255130`. |
| [0.8.0](build/boot/apk-0.8.0-test.json) | PC, [terminal](build/boot/unity-phone-080.json) e APK no Poco | O IL2CPP retornou sucesso. O Unity concluiu 68.546 chamadas indiretas e a GameAssembly concluiu 67.249. A verificação Vulkan acertou três amostras de cor no aparelho. |
| [0.9.0](build/boot/apk-0.9.0-test.json) | PC, [terminal](build/boot/unity-phone-090.json) e APK no Poco | 70.225 chamadas do Unity e 67.249 da GameAssembly. O teste D3D11 apresentou um quadro em 1076 × 444 e o Android conferiu as três amostras. A execução do Unity parou em `0x160e76e10`. |
| [0.10.0](build/coverage/apk-0.10.0-test.json) | PC, terminal e APK no Poco | 83.258 chamadas do Unity e 67.249 da GameAssembly no aparelho. O motor leu 300.856 bytes das configurações e chegou à criação do dispositivo gráfico. |
| [0.11.0](build/coverage/verified-0110/apk-0.11.0-test.json) | PC, terminal e APK no Poco | 130.665 chamadas do Unity e 77.400 da GameAssembly no Android. O Unity leu 716.600 bytes das configurações e 21.504 bytes da biblioteca padrão. O Android verificou as três amostras do teste de vídeo. |
| [0.12.0](build/managed/apk-0.12.0-test.json) | Terminal e APK no Poco | 4.706 shaders e 120 apresentações no teste limitado. Zero chamadas de desenho. O arquivo da primeira cena está ausente no aparelho. |

Na versão 0.8.0 o teste parou em `0x160a89020` ao chamar `0x160a878e0`, que ainda não foi compilada. A seleção dessa versão contém 11.244 funções da UnityPlayer e 2.190 da GameAssembly. Há 574 destinos diretos pendentes no grupo do Unity e quatro no da GameAssembly, além de chamadas indiretas. A execução criou oito threads auxiliares. Uma delas executou e houve duas trocas de contexto. O relatório `ready-0.8.0.json` registra a preparação anterior ao teste físico. A evidência da execução no aparelho está em `apk-0.8.0-test.json` e os artefatos dessa etapa ficam em `build/boot/verified-080`.

O teste 0.8.0 preserva a sequência medida no Poco. Ele registra até 131.072 retornos indiretos do Unity, incluindo chamadas repetidas. Os retornos de `il2cpp_add_internal_call` são medidos à parte. Nenhuma contagem representa uma porcentagem do jogo concluída.

A inicialização usa um ambiente Win64 com escalonamento cooperativo em ARM64. Há suporte parcial para eventos, mutexes, bloqueios de leitura e escrita, argumentos de inicialização, pastas virtuais e um registro de diagnóstico em memória limitado a 256 KiB. O carregador inclui os 163 bytes de `boot.config` e 36 de `app.info` da instalação local. O carregador verifica o SHA-256 de `globalgamemanagers` e só fornece acesso de leitura ao conteúdo. Os canais de saída, chaves de registro e janelas Win32 são internos ao processo. A fila de toque emula o botão esquerdo do mouse. A jogabilidade com os controles de toque ainda precisa de validação. Não há concessão de permissões do Windows, processos auxiliares ou escrita de arquivos no perfil real do usuário. A função de token do Windows retorna serviço sem suporte.

O carregador aplica as realocações de cada módulo, associa os imports às rotinas ARM64 e separa o armazenamento local de thread das duas DLLs. A entrada de `GameAssembly.dll` retornou sucesso. O Unity resolveu 203 símbolos IL2CPP. A inicialização do IL2CPP agora retorna sucesso. Isso confirma que a chamada de inicialização terminou e que a Unity voltou a executar. Ainda faltam outras funções do motor e da GameAssembly, instruções, dados do jogo, integração gráfica, entradas, áudio e testes da campanha.

Na etapa 0.7.0, o carregador reconhece configurações regionais do Windows, o identificador da thread atual e o contexto COM dessa thread. O coletor consegue consultar a pilha, o heap de 192 MiB dessa versão, as alocações de páginas e os intervalos livres do ambiente simulado. A proteção de páginas nessa versão depende de páginas de 4 KiB no Android. O diagnóstico reserva o heap para uma única execução e ainda não reutiliza os blocos liberados.

O contador `metadata_views` mede os mapeamentos em modo de leitura. `metadata_bytes` mede apenas leituras por `ReadFile` e pode ficar em zero com o arquivo mapeado.

A versão 0.8.0 reserva 640 MiB de espaço virtual para o heap do carregador. A mudança acomoda uma única solicitação de 384 MiB mais 46 bytes do Unity após o retorno do IL2CPP. O tamanho reservado não mede o consumo de RAM. A consulta de memória usa um perfil fixo com o total de 7.495.244 KiB medido neste Poco e limita a memória disponível ao espaço restante no heap do carregador. Essa consulta não mede a RAM livre em tempo real. A versão implementa a negociação de versão e a contagem de inicializações do Winsock. O diagnóstico não abre conexões e o APK não pede permissão de internet. As variáveis de ambiente são locais à execução. Nomes de variáveis usam ASCII e seus valores usam UTF-16.

As threads auxiliares têm pilhas, registradores, TLS e contexto COM individuais. Quando uma thread bloqueia em uma espera suportada, outra pode executar. A versão 0.12.0 reserva até quarenta posições de execução, incluindo esperas e temporizadores, para as threads auxiliares durante a sessão, com pilhas Win64 de até 1 MiB. O escalonador não implementa preempção, APCs, precisão de temporizadores ou todas as formas de contenção. Ele interrompe a sessão quando uma espera infinita não pode avançar. O único aviso de exceção tratado é o formato legado de nome de thread. O suporte geral a exceções do Windows ainda está pendente.

O teste temporário anterior por terminal pode ser repetido com `.local\venv\Scripts\python.exe tools/probe_native.py` quando os quatro arquivos já estiverem no aparelho. O teste exige o mesmo Poco e verifica os arquivos pelo SHA-256 antes de usá-los. Ele envia somente o executável de diagnóstico para uma pasta temporária e o remove ao sair. Essa execução auxilia o desenvolvimento e não substitui a comparação com o teste do PC.

## Construção gráfica para Android

O [levantamento Vulkan no Poco](build/boot/poco-vulkan.json) registrou Vulkan 1.3.247 na Mali-G615 MC6. Cinco extensões da [lista de requisitos do DXVK 3](https://github.com/doitsujin/dxvk/wiki/Driver-support) não foram anunciadas, entre elas `VK_EXT_robustness2` e `VK_KHR_maintenance5`.

A biblioteca de teste usa [DXVK Native 1.9.2b](https://github.com/Joshua-Ashton/dxvk-native/tree/c8dc91fabd00cac11d697ccf07426e798393cd40) com código ARM64, instruções NEON e apresentação em `ANativeWindow`. A criação de um dispositivo com todos os requisitos originais devolveu `0x80070057`. O teste limitado solicita apenas os recursos disponíveis para o caminho RGBA. Não há suporte completo para texturas BC, recorte por distância em shaders, múltiplos viewports, modos de preenchimento não sólidos ou mistura de dupla fonte. O nível solicitado à biblioteca de teste não atesta conformidade da GPU com Direct3D 11.

O [teste de leitura](build/dx-android/readback.txt) usa um destino de renderização de 64 × 32. A leitura dos 2.048 pixels de cada um dos três quadros passou. A apresentação da interface usa outra superfície e tem verificação própria. Inicializar a biblioteca de teste não conecta automaticamente as chamadas Direct3D do Unity ao Android.

Para repetir a aferição de hardware no Poco conectado, execute `tools/gpu_caps.py` e `tools/dx_check.py --rgba` com o Python do projeto após construir a biblioteca. Os dois testes removem os arquivos temporários ao sair.

## Compilar a versão experimental a partir dos objetos verificados

A pasta `build/coverage` precisa conter os módulos de inicialização e do Unity já compilados. Os comandos usam o ambiente local e a instalação verificada neste computador.

```powershell
$python = '.\.local\venv\Scripts\python.exe'
$env:ORI_COVERAGE = '1'
& $python tools/bulk_assembly.py
& $python tools/dx_android.py --trial --probe-present --lanes
& $python tools/mobile_unity.py
& $python tools/mobile_assembly.py
& $python tools/effect_inputs.py --supplied 'D:/SteamLibrary/steamapps/common/Ori and the Will of the Wisps/oriwotw_Data/sharedassets2.resource'
& $python tools/apk.py --managed --mobile --profiled
& $python tools/test_compat.py --managed --mobile --effects
& $python tools/test_mobile_android.py
& $python tools/test_bc7.py
& $python tools/test_pad_view.py
& $python tools/test_profile.py --stress
& $python tools/audit_preloads.py
& $python tools/test_mobile_mips.py
& $python tools/test_audio.py --effects
& $python tools/test_managed_inputs.py
& $python tools/test_poco_progress.py
& $python tools/check_scene_refs.py
& $python tools/test_mobile_pool.py
& $python tools/test_managed.py --check
Remove-Item Env:ORI_COVERAGE
```

## Repetir a preparação anterior no computador

Projeto local para a build 5845748 da Steam, app 1057090, Unity 2018.4.24f1. Use PowerShell na raiz do projeto. A preparação a seguir não contata o telefone.

```powershell
$game = 'D:\SteamLibrary\steamapps\common\Ori and the Will of the Wisps'
$python = '.\.local\venv\Scripts\python.exe'
& $python tools/build.py $game
& $python tools/boot.py
& $python tools/assembly.py --verified --compile-only
& $python tools/unity_subset.py --verified
& $python tools/bulk_unity.py
$env:ORI_COVERAGE = '1'
& $python tools/unity_boot.py
Remove-Item Env:ORI_COVERAGE
if (-not (Test-Path .local/dxvk-native)) {
    git clone --depth 1 --branch native-1.9.2b https://github.com/Joshua-Ashton/dxvk-native.git .local/dxvk-native
}
& $python tools/dx_android.py
& $python tools/test_return.py
& $python tools/test_poco.py --prepare
& $python tools/test_poco.py --check
```

A compilação da biblioteca IL2CPP gera um cabeçalho em `build/boot/unity`. O mapa do IL2CPP fica em `tools/assembly-08.txt`. A versão 0.10.0 usa os 60.964 endereços descobertos na UnityPlayer. Os objetos e relatórios atuais ficam em `build/coverage`. Há pontos de parada para instruções ainda não suportadas. A inclusão de um endereço na tabela não garante que todos os caminhos dessa função funcionam. O comando de instalação usa os binários registrados na preparação sem refazer a compilação. Para testar alterações na camada de compatibilidade com os objetos já compilados, use `& $python tools/unity_boot.py` com `$env:ORI_COVERAGE = '1'`. Ao mudar os binários, valide e prepare novamente o pacote.

## Observações sobre o agendamento

A compilação móvel anuncia quatro processadores lógicos virtuais ao jogo e executa as tarefas cooperativas em uma thread. A compilação básica anuncia um processador. As rotinas de afinidade só aceitam o grupo zero. As funções de agendamento UMS retornam o erro de operação incompatível, conforme descrito pela [Microsoft para CreateUmsCompletionList](https://learn.microsoft.com/en-us/windows/desktop/api/winbase/nf-winbase-createumscompletionlist). As rotinas de espera e temporização usam o relógio monotônico do Android e posições de execução privadas. O tratamento de exceções C++ permanece incompleto.

## Referências

- A camada de compatibilidade segue as estruturas da Microsoft para [criação de janelas](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-createwindowexw) e [leitura da pilha x64](https://learn.microsoft.com/en-us/cpp/build/exception-handling-x64?view=msvc-170). O suporte é parcial.

- [GlobalMemoryStatusEx](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-globalmemorystatusex), [WSAStartup](https://learn.microsoft.com/en-us/windows/win32/api/winsock/nf-winsock-wsastartup), [CreateThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createthread), [nomes de threads](https://learn.microsoft.com/en-us/visualstudio/debugger/tips-for-debugging-threads?view=vs-2022), [espera por objeto](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobjectex) e [variáveis de ambiente](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-setenvironmentvariablew).
- Documentação da Microsoft sobre [consultas de memória](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualquery), [mapeamento de arquivo](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-mapviewoffile), [dados regionais](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-getlocaleinfow) e [inicialização do COM](https://learn.microsoft.com/en-us/windows/win32/api/combaseapi/nf-combaseapi-coinitializeex).
- [Registro de mensagens do Windows](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-registerwindowmessagea), [argumentos](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-commandlinetoargvw), [metadados de arquivos](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/ns-fileapi-win32_file_attribute_data) e [pastas do perfil](https://learn.microsoft.com/en-us/windows/win32/api/shlobj_core/nf-shlobj_core-shgetfolderpathw).
- [WotW-Recomp](https://github.com/MathiasKowoll/WotW-Recomp/tree/05e36baabc16c655be19999a7aee107527f1b9ab) em `.local/WotW-Recomp`, referência original para macOS.
- [Recomp-Framework](https://github.com/MathiasKowoll/Recomp-Framework/tree/8b677007b1b1f351e726f93c30b4506c3eff7a66), ramo wotw-port, em `.local/Recomp-Framework-wotw`.
- Android NDK r27d, Build Tools 35, android.jar API 35, platform-tools 37, JDK 17 e Python 3.10 com capstone 5.0.6, lief 0.16.6 e unicorn 2.1.4.

