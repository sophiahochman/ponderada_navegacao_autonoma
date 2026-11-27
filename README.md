# Navegação autônoma em labirinto

Solução para a atividade de navegação autônoma com o simulador [Culling Games](https://github.com/rmnicola/culling_games). A primeira parte calcula uma rota com o mapa completo. A segunda explora o labirinto pelos sensores, salva o mapa observado e percorre a rota calculada a partir dele.

## Como funciona

Cada célula livre é um vértice; movimentos para cima, baixo, esquerda e direita são arestas de custo 1. A busca em largura (BFS) encontra uma rota com o menor número de movimentos e reconstrói a sequência de direções por meio dos predecessores. Sua complexidade é O(V + E), para V células e E conexões.

Na parte 2, uma busca em profundidade (DFS) percorre as células livres e retorna pelo mesmo caminho quando encontra um beco sem saída. O mapa começa na coordenada relativa `(0, 0)`, sem consultar `/get_map`. Os sensores informam também as diagonais, mas os movimentos são ortogonais. O programa explora todos os espaços alcançáveis sem pisar no alvo: no simulador, entrar nele encerra a partida. Essa restrição não impede encontrar o caminho mínimo até o alvo, pois uma rota mínima termina nele e não precisa atravessá-lo antes. Depois, a BFS calcula a rota, o mapa é salvo em JSON, o jogo é reiniciado e a rota é executada.

Na opção `--comparar`, após a exploração, o programa consulta `/get_map` apenas para calcular uma referência e comparar os comprimentos. A comparação ocorre antes do reset; ela não alimenta o mapa explorado. Cada movimento confere a resposta do serviço. A primeira posição absoluta é aprendida pela resposta do primeiro movimento; os movimentos seguintes são conferidos pela variação de coordenadas.

## Preparação

São necessários ROS 2, `colcon`, Python 3 e Pygame. Use uma distribuição de ROS 2 compatível com seu sistema; consulte a [documentação do ROS 2](https://docs.ros.org/en/jazzy/Installation.html) para a instalação. O Node.js não é usado nesta solução. O Ubuntu deste computador é 26.04 e não tem ROS 2 configurado; confirme a compatibilidade da distribuição escolhida ou use um ambiente compatível, como Ubuntu 24.04 com ROS 2 Jazzy.

Em um terminal, baixe e compile o simulador fora desta pasta:

```bash
git clone https://github.com/rmnicola/culling_games.git ~/culling_games
cd ~/culling_games
source /opt/ros/jazzy/setup.bash  # ajuste para sua distribuição
colcon build
source install/setup.bash
ros2 run cg maze -- --map 1.csv
```

Para outros mapas, troque `1.csv` pelo nome de um arquivo incluído no simulador. Mantenha a janela do jogo aberta. Em outro terminal, carregue os mesmos ambientes ROS e vá até a raiz deste repositório:

```bash
source /opt/ros/jazzy/setup.bash
source ~/culling_games/install/setup.bash
cd /caminho/para/ponderada_navegacao_autonoma
```

Os comandos abaixo devem ser executados nesse segundo terminal. Inicie com o robô na posição inicial; entre execuções, reinicie o mesmo mapa com a tecla `r` no teleop ou com:

```bash
ros2 service call /reset cg_interfaces/srv/Reset "{is_random: false, map_name: ''}"
```

### Parte 1: mapa conhecido

```bash
python3 -m navegacao.ros_runner 1
```

O programa lê `/get_map`, calcula a rota e chama `/move_command` para cada passo. Se não houver caminho, informa o erro.

### Parte 2: exploração e reprodução

Com o jogo novamente no início:

```bash
python3 -m navegacao.ros_runner 2 --comparar
```

A exploração pode demorar, especialmente em mapas abertos: cada célula alcançável é visitada e há uma espera por leituras dos sensores. O arquivo `resultados/mapeamento.json` registra as células observadas, a origem e o alvo relativos, o número de movimentos da exploração, a rota e o comprimento de referência. Use `--saida caminho.json` para escolher outro arquivo. Omitir `--comparar` dispensa a leitura de `/get_map` também na verificação.

O serviço de reset do simulador agenda a reinicialização para o próximo quadro; o cliente espera antes de reproduzir a rota. Os sensores não carregam timestamp, então o cliente coleta mensagens por 150 ms após os movimentos. A execução pressupõe um simulador local responsivo e um único robô sendo comandado; não mova o robô manualmente durante o processo. Uma demora incomum no reset ou nos sensores pode exigir nova execução.

## Testes

A lógica de busca e exploração pode ser testada sem ROS:

```bash
python3 -m unittest discover -s tests -v
```

Os testes incluem becos, ciclos, alvo inacessível e alvo que bloqueia passagem. Se o repositório do simulador estiver em `.local/simulador`, também testam seus mapas em um simulador de movimentos simplificado; caso contrário, esse teste é ignorado. A comparação nesse teste valida o comprimento e a execução da rota. A execução real com ROS no mapa `1.csv` está registrada abaixo.

### Ambiente Docker preparado neste computador

O contêiner local chama-se `ponderada-labirinto`. Enquanto ele estiver aberto, execute a parte 1 com:

```bash
docker exec ponderada-labirinto bash -c 'source /opt/ros/jazzy/setup.bash && source /opt/culling_games/install/setup.bash && cd /projeto && /usr/bin/python3 -m navegacao.ros_runner 1'
```

Para a parte 2, reinicie primeiro o jogo e execute:

```bash
docker exec ponderada-labirinto bash -c 'source /opt/ros/jazzy/setup.bash && source /opt/culling_games/install/setup.bash && cd /projeto && /usr/bin/python3 -m navegacao.ros_runner 2 --comparar'
```

Se o seu usuário não tiver acesso ao Docker, use `sudo docker` ou configure o acesso ao serviço Docker. Essa imagem e esse contêiner são locais; não fazem parte do repositório. A preparação do zero está descrita na seção anterior.

## Arquivos

- `navegacao/algoritmos.py`: BFS, exploração e representação das direções.
- `navegacao/ros_runner.py`: comunicação com serviços e sensores do simulador.
- `tests/test_algoritmos.py`: testes independentes de ROS.
- `resultados/`: destino padrão do mapa gerado na execução.
- `resultados/mapa_1_validado.json`: mapa e rota produzidos na execução real de `1.csv` em 25/11; o arquivo padrão `mapeamento.json` é ignorado para preservar esse registro.

## Registro de evolução

### 24/11/2026

Comecei lendo o enunciado e o código do simulador para entender as interfaces: mapa completo, sensores ao redor do robô, comando de movimento e reset. Na primeira parte, implementei a busca em largura (BFS) para encontrar a rota mais curta. Para a segunda, usei uma busca em profundidade (DFS) com retorno pelos caminhos já percorridos. Separei os algoritmos da comunicação com ROS para testar a lógica sem abrir o jogo toda vez.

A primeira dificuldade apareceu ao perceber que o simulador encerra a partida quando o robô entra no alvo. Ajustei a exploração para reconhecê-lo pelos sensores, guardar sua posição e deixar a entrada nele para a reprodução da rota. Isso me ajudou a entender melhor a diferença entre encontrar o alvo e mapear o suficiente para calcular a menor rota.

Os testes da lógica passaram, inclusive com os 11 mapas disponíveis no repositório do simulador. No primeiro teste com ROS, feito em um contêiner sem janela, os sensores funcionaram, mas uma chamada de movimento passou do limite de 10 segundos. Naquele momento, ainda não consegui concluir a execução real.

### 25/11/2026

Preparei um ambiente Docker com ROS 2 Jazzy e Pygame e abri o mapa `1.csv` na janela do simulador. A parte 1 chegou ao alvo com uma rota de 102 movimentos. Depois reiniciei o mapa e rodei a parte 2: a exploração levou 780 movimentos, e a rota calculada a partir do mapa criado também teve 102 passos. O programa reiniciou o jogo e conseguiu percorrer essa rota até o alvo.

Foi nessa execução que consegui relacionar os dois algoritmos. A DFS precisou visitar e revisitar corredores para construir o mapa; a BFS usou esse mapa para escolher o caminho curto. O teste sem janela havia falhado, mas com a janela aberta as duas partes terminaram. A causa exata do tempo limite anterior não foi identificada.

### 27/11/2026

Revisei o enunciado, o código e os comandos do README antes da entrega. Guardei em `resultados/mapa_1_validado.json` o mapa da execução real: 841 células observadas, 780 movimentos de exploração e uma rota de 102 passos, igual ao comprimento calculado com o mapa completo. Também ajustei o teste opcional para procurar os mapas do simulador no diretório usado neste computador.

Essa revisão mostrou por que é útil guardar evidências junto com o código: os testes da lógica verificam os algoritmos, enquanto a execução no ROS mostra que eles controlam o robô no simulador. Ainda preciso conferir o link público do repositório antes de enviar a atividade.

## Conclusão

Consegui resolver as duas partes da atividade no mapa `1.csv`. Com o mapa completo, a BFS encontrou uma rota de 102 movimentos. Depois, o robô explorou o labirinto pelos sensores, construiu seu próprio mapa e reproduziu uma rota com o mesmo comprimento. Esse resultado mostra que o mapa criado foi suficiente para chegar ao alvo pelo menor caminho nesse teste.

A maior dificuldade foi adaptar a exploração ao comportamento do simulador, que encerra a partida assim que o robô entra no alvo. Ao resolver isso, entendi melhor como a DFS ajuda a descobrir o ambiente e como a BFS usa o mapa resultante para escolher a rota. Os outros mapas passaram nos testes da lógica; a execução completa com ROS foi feita no `1.csv`.
