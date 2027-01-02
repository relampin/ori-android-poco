# 0.20.57 · Inicialização em 1080p no POCO X6 Pro

## Hipótese

Na [0.20.56](estado-0.20.56.md#preparação-do-teste-em-1080p) a bateria chegou ao fim da pausa no título acima do limite de 40,2 °C em três sessões. Na tentativa iniciada a 37,2 °C, a janela do Android levou 262,1 s até a pausa. Em quatro blocos de 120 quadros da cena 307, o tempo médio da chamada de apresentação ficou entre 22 e 25 ms, com cerca de 0,3 ms de CPU na thread por chamada. Esse tempo inclui espera. A hipótese é que apresentar menos imagens durante essa etapa reduza o tempo total de abertura ou a subida de temperatura.

## Experimento

O [controle de apresentação](../android/managed/startup_present.h) funciona no APK de comparação com o perfil da 0.20.56, DXVK com blocos de 8 MiB e pedido de 1920 × 1080. O caminho de abertura pelo ícone continua em 720p.

* Na cena 307, é preciso haver avanço do contador de shaders, uma amostra com imagem nos últimos 120 quadros e uma chamada sem sincronização nem sinalizadores especiais.
* A ponte pode trocar uma apresentação por `DXGI_PRESENT_TEST`. Ela devolve o resultado do DXVK, mantém a preparação da cena e aguarda uma apresentação real bem-sucedida para autorizar outro teste. As sondagens ficam fora da contagem de apresentações.
* A primeira saída da cena ou entrada de controle desativa a intervenção até o fim do processo. O analisador verifica os dois eventos `StartupPresent` antes da pausa no título.
* O teste usa o mesmo perfil do LLVM nas duas resoluções. Na cena 299, o executor alterna a lógica com e sem PGO na mesma sessão. O SurfaceFlinger fornece as apresentações efetivas. A comparação exige buffers da resolução solicitada e pelo menos uma rodada completa ABBA após o aquecimento.

## Reproduzir

Com a variante `0.20.57-pgo-use` instalada, use o ambiente Python local conforme as [instruções da 0.20.56](estado-0.20.56.md). Para o controle de abertura, retire somente `--startup-present`.

```powershell
& $python -B tools/poco_reuse.py resources-wide --paired 1080 --cool-title --startup-present
& $python -B tools/poco_startup.py HISTORICO TERMICO_JSONL PID --require-startup-present
& $python -B tools/poco_pgo_bench.py PREFIXO PID 1080 HISTORICO_DA_PARTIDA
```

O primeiro comando abre o app. Os demais dependem de evidência externa. Guarde o logcat em formato `threadtime` desde a abertura, inclusive as tags OriNative, OriTextures, OriJobs e OriPerf. Registre no arquivo térmico uma linha JSON por leitura com `[epoch_em_segundos, [temperaturas_de_bateria_em_C], estado_termico]`. O analisador aceita a diferença de relógio PC menos celular em segundos com `--clock-offset`. Use a mesma zona horária. A faixa no título considera o maior sensor de cada leitura até dez segundos antes ou depois da pausa. A temperatura com o USB conectado não permite concluir o consumo em watts.

O monitor local permite retomar a pausa até 38,9 °C. Ao expirar, exige três leituras recentes de até 40,2 °C e estado térmico zero. O ensaio é interrompido com qualquer leitura de bateria a partir de 44,5 °C ou estado térmico a partir de 2. Faça a coleta da partida assim que aparecerem `PlayStart` e `ResourcesOn`. Para reanalisar medições salvas, acrescente `--replay` ao último comando.

## Verificações de 02/01/2027

O APK assinado `8c77d2f1808a72b1d3ad8a333e990256377f077e23f29d157433784199b0e5bf` foi instalado por atualização no POCO. O PC verificou 9.504 caminhos ARM64, o teste de apresentação com 4.000 ciclos sintéticos, 64 casos de pausa e 142 testes Python. A compilação preservou a biblioteca DXVK da comparação anterior.

## Abertura medida em 02/01/2027

| Medida | 0.20.56 · referência | 0.20.57 · apresentação seletiva |
| --- | ---: | ---: |
| Janela até a pausa no título | 262,10 s | 271,68 s |
| Maior sensor na primeira amostra | 37,3 °C | 36,9 °C |
| Faixa perto da pausa | 40,5 °C | 39,7 a 40,1 °C |
| Aumento até o máximo dessa faixa | 3,2 °C | 3,2 °C |
| Contador de shaders | 47.874 | 47.874 |
| Apresentações reais até a pausa | 5.303 | 3.134 |
| Sondagens em lugar de apresentações | 0 | 2.021 |

Na 0.20.57 a primeira sondagem ocorreu após a amostra visível do quadro 20. O último marcador confirmou a desativação na cena 304, com 2.041 apresentações reais. O pedido de resolução foi o mesmo nas duas sessões. A referência exclui uma tentativa com entrada de controle durante a cena 307. A leitura de bateria do Android antes de iniciar a referência era 37,2 °C. O maior sensor da primeira amostra após abrir a janela registrou 37,3 °C.

Os blocos completos de `PresentTiming` observados durante o carregamento da cena 307 cobriram 3.959 intervalos na referência e 2.039 no experimento. A soma das médias ponderadas pelo número de amostras indica onde o tempo foi gasto na thread que apresenta os quadros.

| Tempo acumulado aproximado | Referência | Experimento |
| --- | ---: | ---: |
| Dentro de Present | 92,46 s | 0,67 s |
| Entre apresentações | 67,33 s | 162,11 s |
| CPU da thread dentro de Present | 1,19 s | 0,19 s |
| CPU da thread entre apresentações | 63,86 s | 66,40 s |

Os blocos cobrem durações ligeiramente diferentes e incluem trabalho do jogo entre as apresentações. O teste evitou apresentações, mas o tempo medido fora delas cresceu. A abertura levou 9,58 s a mais e a diferença de temperatura já existia no início. Uma sessão por variante não permite atribuir a diferença à mudança com segurança. A opção continua desligada por padrão.

Ao fim de 24 minutos com a tela ligada, as três últimas leituras máximas ficaram em 40,7 °C, com estado térmico zero. O monitor encerrou o jogo antes da partida. A geração 5.318 foi reaberta sem recuperação e houve 38 gravações consecutivas até 5.356. Essa sessão não gerou FPS da cena 299.

## Experimento separado com a tela apagada

Use `--screen-rest` no lugar de `--startup-present` com o segundo APK da 0.20.57. Em Android 14 ou superior, o teste usa o [ciclo de vida da superfície vinculado à janela](https://developer.android.com/reference/android/view/SurfaceView#SURFACE_LIFECYCLE_FOLLOWS_ATTACHMENT). Espere aparecer `ScreenRest armed` junto com a pausa no título antes de apagar a tela. O teste não altera as configurações de bloqueio ou de energia do sistema.

Nesse modo, o temporizador não retoma a renderização com o celular bloqueado. A pausa depende do retorno do usuário ao app com a mesma superfície válida, tela interativa, foco, Android desbloqueado, estado térmico zero e bateria de até 38,9 °C. O monitor local encerra uma espera sem retorno após 22 minutos no título estável. Se estiver usando só o iniciador da linha de comando, é necessário encerrar manualmente um teste que fique aguardando. A análise da partida exige que a mesma geração da superfície apareça ao pausar e ao retomar.

O segundo APK, de SHA-256 `e74ed7cf721b21d22c9cd90b7f5826f86419b93eb8945b8eab06027bf9cf250a`, passou em 144 testes Python, 128 casos de pausa ARM64 e na verificação de 9.504 caminhos do executor.

No aparelho, esse APK reabriu a geração 5.356 e gravou até 5.394. Com a apresentação normal, chegou ao título em 261,01 s, com 47.874 shaders. O maior sensor subiu de 37,8 para 41,0 °C. Ao apagar a tela, o Android informou a perda da superfície e a desconexão da fila BLAST. O monitor encerrou a sessão no título. A política de ciclo de vida sozinha foi insuficiente nesse dispositivo.

## Recriar a saída de vídeo após o desbloqueio

O terceiro APK `e8d040f60c038dded5a584c23bbb2a7560bf5c134ad9a9340f7ad8b79051bf94` aceita uma única destruição seguida de criação no mesmo proprietário durante a pausa. A janela substituta precisa ter 1920 × 1080. O código retém uma referência à janela nova, aguarda o fim das submissões e o dispositivo ocioso, libera as vistas antigas e cria outro apresentador. O buffer usado pelo jogo permanece no dispositivo. Os demais ensaios continuam com a opção desligada.

Para reproduzir essa variante, use a mesma preparação da comparação com PGO e adicione a opção de janela ao compilar e verificar.

```powershell
& $python -B tools/dx_android.py --trial --probe-present --lanes --stage-updates --compact-pool --title-window
& $python -B tools/apk.py --managed --mobile --profiled --pgo-use --title-window
& $python -B tools/test_managed.py --variant pgo-use --title-window --check
& $python -B tools/test_title_window.py
& $python -B tools/test_presenter.py
& $python -B tools/poco_reuse.py resources-wide --paired 1080 --cool-title --screen-rest
```

A opção de janela cria uma biblioteca separada do DXVK com o mesmo bloco de 8 MiB. O ensaio no PC validou a propriedade das referências em ARM64 com janelas simuladas, a rejeição de resoluções divergentes e o descarte repetido. Após uma perda de superfície, o analisador exige uma sequência única de perda, substituição e confirmação na thread de apresentação. O roteiro local verifica pixels visíveis antes de acionar os menus.
