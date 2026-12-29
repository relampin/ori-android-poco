# Ori no POCO X6 Pro · Estado da 0.20.55

29 de dezembro de 2026 · [Código avaliado](https://github.com/relampin/ori-android-poco/tree/ab0955e734ca825fc3ee194543d69b420bb0f92c) · [Histórico do port](../README.md) · [Medições e condições dos ensaios](../DESEMPENHO.md)

**O jogo abre, exibe o personagem e aceita comandos no Pântano Tinteiro.** A versão experimental chegou a 16,49 FPS em um percurso a 1280 × 720. A maior pausa foi de 1,96 s. A meta é sustentar pelo menos 30 FPS. Ainda faltam validar a estabilidade nas transições, proteger o progresso quando uma gravação falha e testar o restante do jogo.

O port combina código recompilado para ARM64, uma camada de compatibilidade com Win64 e Direct3D 11 sobre Vulkan via DXVK. O áudio Wwise continua desativado. A campanha completa e o desempenho a 1080p ficam fora desta validação.

## O que já funciona e o que foi testado

| Versões | Resultado |
| --- | --- |
| 0.20.8 a 0.20.13 | A correção da tradução de texturas permitiu exibir a abertura e a tela de título. O teste de 1280 × 720 passou de zero a 921.600 pixels corretos. |
| 0.20.14 a 0.20.26 | O teste avançou pelo prólogo e retomou a partida na cena 299. O [ajuste de fluxo único](../tools/mobile_stream0.py) preservou a geometria na Mali-G615 sem exigir `geometryStreams`. O Poco exibiu Ori e a interface. Movimento, salto e aterrissagem responderam ao toque. |
| 0.20.27 a 0.20.47 | As medições separaram lógica, preparação gráfica e apresentação. As rotinas 426 e 610 passaram a trabalhar juntas no caminho normal de 720p. A rotina 330 adicional ficou em teste. |
| 0.20.48 a 0.20.51 | Foram avaliadas 439 funções do Unity e 99 do GameAssembly. A lógica e a renderização ganharam estado local separado, mas ainda se alternam. Restringir a afinidade do DXVK e reescrever um trecho da 426 em C++ não trouxe ganho suficiente para adotar essas variantes. |
| 0.20.52 e 0.20.53 | A leitura antecipada e a descompressão BC7 paralela passaram por testes isolados. O desvio de pequenas atualizações por buffer intermediário completou duas subidas. Só uma delas exigiu a carga adicional da área. A falha original continua em investigação. |
| 0.20.54 e 0.20.55 | O diagnóstico manteve o mesmo caminho do DXVK para comparar a tarefa 0. A perda do início do log na 0.20.54 excluiu aquele percurso da comparação. A 0.20.55 preservou a abertura, conferiu as entradas antes de mover o personagem e testou blocos de 8 MiB. |

## Medições do Poco em 27/12

### Movimento na cena 299

Mesmo APK, blocos de 8 MiB, transferência intermediária, 16 comandos no percurso `hill` e bateria a 39,5 °C em ambas as aberturas. Os tempos vêm do SurfaceFlinger, com os cronômetros internos por tarefa desligados. A reanálise dos dois históricos no PC conferiu os números publicados.

| Perfil | Intervalos | Duração | FPS | 1% low | Quadro médio | p95 | Pausas > 200 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2471 · controle | 961 | 64,610 s | 14,87 | 2,09 | 67,23 ms | 116,19 ms | 15 |
| 2540 · 538 funções | 1.066 | 64,643 s | 16,49 | 2,51 | 60,64 ms | 97,44 ms | 11 |

**Diferença observada de 1,62 FPS (+10,87%).** Houve um percurso válido por perfil. O lote foi medido primeiro e o PC verificou arquivos durante o controle. É preciso repetir com a ordem invertida. Os 17,25 FPS da 0.20.53 vieram de outros trechos e condições. Não há base para comparar diretamente as versões.

Para 30 FPS, cada quadro dispõe de 33,33 ms. Ainda faltou reduzir 27,31 ms do quadro médio com o lote. O tempo da GPU não foi medido e a amostra foi insuficiente para o 0,1% low.

### Personagem parado

Foram seis janelas de 120 quadros depois do aquecimento, duas por perfil, na mesma sessão. O [diagnóstico de CPU](../tools/poco_batch.py) usa cronômetros internos.

| Perfil | CPU da lógica | Quadro completo | p95 do quadro |
| --- | ---: | ---: | ---: |
| 2471 · controle | 38,44 ms | 54,79 ms | 56,82 ms |
| 2540 · 538 funções | 35,35 ms | 52,34 ms | 64,25 ms |
| 2541 · 538 funções e rotina 330 | 33,20 ms | 49,51 ms | 54,24 ms |

Os 33,20 ms correspondem apenas à tarefa 0 em repouso. Todos os 720 quadros completos excederam 33,33 ms. Falta medir o perfil 2541 em movimento.

## Conferência da auditoria em 28/12

[Relatório inicial e comentários](https://github.com/relampin/ori-android-poco/issues/1) · [Planejamento](https://github.com/relampin/ori-android-poco/issues/2) · [Revisão de Clovis e Muse da 0.20.55](https://github.com/relampin/ori-android-poco/issues/2#issuecomment-8148559303)

### Persistência do perfil · reproduzido no PC

O [alerta de 17/12](https://github.com/relampin/ori-android-poco/issues/1#issuecomment-7800976275) continua válido. O ensaio usou o núcleo ARM64 compilado em modo offline, o ambiente de [teste do perfil](../tools/test_profile.py) e dados fictícios. Não há evidência de perda de progresso no Poco.

1. Criar um perfil com arquivos de origem e destino diferentes e um diretório vazio.
2. Injetar uma falha em `write` ou `fsync` do arquivo temporário antes da substituição. Confirmar erro 112 e conferir por uma segunda leitura que o disco ainda contém o perfil anterior.
3. Na sessão original, retirar a falha, salvar um terceiro arquivo independente e reabrir o perfil em uma nova CPU virtual.

| Operação rejeitada | Resultado após a gravação independente nos dois tipos de falha |
| --- | --- |
| `DeleteFileW` | O arquivo desapareceu. |
| `MoveFileExW` | A origem desapareceu e o destino foi substituído. |
| `CopyFileW` | O destino foi sobrescrito. |
| `SetFileAttributesW` | Os atributos mudaram. |
| `CreateDirectoryW` | A pasta apareceu. |
| `RemoveDirectoryW` e `CloseHandle` ao substituir arquivo | Os dois controles preservaram o estado anterior. |

Em **10 das 14 combinações** a operação rejeitada chegou ao disco mais tarde. O estado em memória já tinha mudado quando a gravação falhou. Conferir [files.h](../android/files.h#L447-L545), [session_files.h](../android/session_files.h#L119-L147) e [profile.h](../android/profile.h#L90-L95). A falha de sincronização do diretório depois da renomeação precisa de teste separado.

### Duas quedas no driver Mali

| Situação | Evidência | Limite da conclusão |
| --- | --- | --- |
| [Subida nas versões 0.20.52 e 0.20.53](https://github.com/relampin/ori-android-poco/issues/1#issuecomment-7884390053) | A thread de comandos do DXVK caiu em `vkCmdUpdateBuffer` no caminho original. | A aproximação `hill` da 0.20.55 termina antes da subida `climb`. As duas passagens com transferência intermediária ainda são insuficientes para declarar a queda corrigida. |
| Entrada na partida da 0.20.55 | Com blocos de 16 MiB, houve uma interrupção térmica e, em outra tentativa, queda em `vkMapMemory` na thread Unity ARM64, antes da vinculação do buffer. | A pilha identifica a chamada. A origem da falha no driver e uma possível relação com quedas anteriores na vinculação permanecem em aberto. |

Com [blocos de 8 MiB](../tools/mobile_pool.py), quatro sessões chegaram à cena 299. Uma mediu CPU, duas renderam percursos válidos e uma foi excluída por entradas extras. O pedido de 32 MiB continuou inteiro, com `dedicated=0` no registro. O tamanho do bloco pode reduzir a reserva ociosa. A amostra ainda não permite atribuir a ele a estabilidade da entrada.

### Outros pontos conferidos

| Ponto | Veredito |
| --- | --- |
| Vetor de instâncias em `SetShader` | **Refutado no trecho testado.** A [captura](../android/managed/split.c#L199-L230) copia os ponteiros de 64 bits e redireciona o argumento. Nos slots 9, 11 e 23, zero resultou em nulo, uma e 16 instâncias sobreviveram à sobrescrita da origem e 17 recusaram a captura. O ensaio isolado em ARM64 emulado não verifica a duração dos objetos COM ou o driver. |
| Esperas e eventos | [Contenção de SRWLock](../android/boot.c#L1253-L1269) e [certas esperas múltiplas](../android/desktop.h#L762-L773) podem encerrar a execução. Há restrições na duplicação e na checagem de tipos de eventos. O [escalonador](../android/workers.h#L556-L565) exclui tarefas com callback do reúso. Falta demonstrar o impacto no percurso. |
| Medição | Há consultas repetidas ao logcat no diagnóstico e [antes dos comandos](../tools/poco_route.py#L228-L268). A [junção dos históricos](../tools/poco_resources.py#L93-L109) tem custo quadrático no pior caso no PC. A interferência no p95 em repouso permanece hipótese. |
| Identidade dos testes | Os dois APKs usam versão 0.20.55 e código 118. Conferir o SHA do APK e o tamanho do bloco em execução. A [nova tentativa de abertura](../android/managed/MainActivity.java#L377-L430) ocorre antes de configurar o experimento. Os percursos tiveram processos diferentes. |
| Memória e afinidade | A [alocação de páginas](../android/boot.c#L1589-L1603) cresce sem liberação equivalente. Blocos grandes já limpos podem evitar zeramento integral. A [política de afinidade](../android/dx/render_lanes.c#L30-L69) registra o dono antes da validação final. A relação dessas condições com as pausas segue em investigação. |
| Caminhos de arquivo | A [cópia do nome](../android/managed/surface.c#L118-L128) precisa conferir o comprimento. Incluir testes nos limites do destino. |

**28 testes selecionados passaram no PC.** A reanálise do SurfaceFlinger, a reprodução das falhas de gravação e a verificação isolada de `SetShader` foram ensaios adicionais. Para repetir a seleção em um ambiente Python com as dependências do projeto, execute a partir da raiz.

```sh
python -B -m unittest discover -s tools -p "test_poco_frames.py"
python -B -m unittest discover -s tools -p "test_poco_resources.py"
python -B -m unittest discover -s tools -p "test_poco_batch.py"
python -B -m unittest discover -s tools -p "test_poco_split.py"
python -B -m unittest discover -s tools -p "test_poco_stages.py"
```

## Ordem proposta para os próximos testes

1. **Proteger o progresso.** Restaurar o estado em memória se a gravação falhar antes da publicação. Exigir que os 14 casos preservem o estado esperado após reabrir e que o terceiro arquivo sobreviva.
2. **Investigar as quedas separadamente.** Preservar a correção de geometria. Isolar o tamanho dos blocos na abertura e o caminho de transferência na subida. Registrar carregamento efetivo da área, quedas por tentativa e interrupções térmicas. Manter os caminhos que falharam fora do uso normal.
3. **Repetir a medição.** Distinguir as variantes do APK, capturar um fluxo contínuo de log sem perder a abertura e analisar depois. Preservar as verificações de cena, entradas e temperatura. Alternar a ordem, com o PC ocioso, até obter pelo menos três percursos por perfil. Só então medir a rotina 330 em movimento.
4. **Ampliar a cobertura.** Testar contenção, cancelamento e reúso de tarefas antes de ampliar a execução simultânea. Propor CI com uma seleção explícita de testes offline e documentar dependências e licenças antes de integrar à branch principal.

Esta atualização documenta os resultados e o plano. As correções pendentes continuam abertas. Os registros brutos, perfis, instaladores e arquivos do jogo permanecem locais.
