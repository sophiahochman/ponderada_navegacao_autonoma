"""Cliente ROS 2 para as duas etapas do labirinto Culling Games."""
import argparse
import json
from pathlib import Path
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from cg_interfaces.msg import RobotSensors
from cg_interfaces.srv import GetMap, MoveCmd, Reset
from .algoritmos import DIRECOES, SENSORES, explorar, menor_rota, soma


class Navegador(Node):
    def __init__(self):
        super().__init__('navegacao_autonoma')
        self.movimento = self.create_client(MoveCmd, '/move_command')
        self.mapa = self.create_client(GetMap, '/get_map')
        self.reset = self.create_client(Reset, '/reset')
        self.ultima_leitura = None
        self.create_subscription(RobotSensors, '/culling_games/robot_sensors',
                                 self.receber, qos_profile_sensor_data)
        self.posicao_absoluta = None

    def receber(self, msg):
        self.ultima_leitura = {nome: getattr(msg, nome) for nome in SENSORES}

    def chamar(self, cliente, pedido):
        if not cliente.wait_for_service(timeout_sec=10.0):
            raise RuntimeError(f'Serviço indisponível: {cliente.srv_name}')
        futuro = cliente.call_async(pedido)
        rclpy.spin_until_future_complete(self, futuro, timeout_sec=10.0)
        if not futuro.done():
            raise RuntimeError(f'Tempo esgotado: {cliente.srv_name}')
        resultado = futuro.result()
        if resultado is None:
            raise RuntimeError(f'Falha na chamada: {cliente.srv_name}')
        return resultado

    def sensores(self):
        # O tópico não tem timestamp; consumimos mensagens por 150 ms após cada movimento.
        self.ultima_leitura = None
        descoberta = time.monotonic() + 10.0
        while self.ultima_leitura is None and time.monotonic() < descoberta:
            rclpy.spin_once(self, timeout_sec=0.1)
        if self.ultima_leitura is None:
            raise RuntimeError('Nenhuma leitura dos sensores recebida em 10 segundos')
        limite = time.monotonic() + 0.15
        while time.monotonic() < limite:
            rclpy.spin_once(self, timeout_sec=0.02)
        return self.ultima_leitura

    def mover(self, direcao):
        pedido = MoveCmd.Request()
        pedido.direction = direcao
        resposta = self.chamar(self.movimento, pedido)
        pos = tuple(resposta.robot_pos)
        if not resposta.success:
            raise RuntimeError(f'Movimento {direcao} recusado na posição {pos}')
        if self.posicao_absoluta is not None and pos != soma(self.posicao_absoluta, DIRECOES[direcao]):
            raise RuntimeError(f'Posição inesperada após {direcao}: {pos}')
        self.posicao_absoluta = pos

    def mapa_completo(self):
        resposta = self.chamar(self.mapa, GetMap.Request())
        linhas, colunas = resposta.occupancy_grid_shape
        dados = resposta.occupancy_grid_flattened
        if len(dados) != linhas * colunas:
            raise RuntimeError('Dimensões inválidas no mapa recebido')
        mapa = {(i, j): dados[i * colunas + j] for i in range(linhas) for j in range(colunas)}
        inicios = [p for p, v in mapa.items() if v == 'r']
        alvos = [p for p, v in mapa.items() if v == 't']
        if len(inicios) != 1 or len(alvos) != 1:
            raise RuntimeError('Mapa deve ter exatamente um robô e um alvo; reinicie o jogo')
        return mapa, inicios[0], alvos[0]

    def reiniciar(self):
        pedido = Reset.Request()
        pedido.is_random = False
        pedido.map_name = ''
        resposta = self.chamar(self.reset, pedido)
        if not resposta.success:
            raise RuntimeError('O simulador recusou o reset')
        # O serviço agenda o reset, que só é aplicado no próximo quadro do jogo.
        time.sleep(0.5)
        self.posicao_absoluta = None
        self.sensores()
        return resposta.loaded_map_name


def executar_rota(no, rota):
    for direcao in rota:
        no.mover(direcao)


def main():
    parser = argparse.ArgumentParser(description='Navegação autônoma no Culling Games')
    parser.add_argument('parte', choices=['1', '2'])
    parser.add_argument('--comparar', action='store_true', help='Compara parte 2 com /get_map após exploração')
    parser.add_argument('--saida', default='resultados/mapeamento.json')
    args = parser.parse_args()
    rclpy.init()
    no = Navegador()
    try:
        if args.parte == '1':
            mapa, inicio, alvo = no.mapa_completo()
            rota = menor_rota(mapa, inicio, alvo)
            if rota is None:
                raise RuntimeError('Alvo inalcançável no mapa completo')
            print(f'Parte 1: rota ótima com {len(rota)} movimentos: {rota}', flush=True)
            executar_rota(no, rota)
        else:
            print('Explorando sem entrar no alvo...', flush=True)
            mapa, inicio, alvo, movimentos = explorar(no.sensores, no.mover)
            if alvo is None:
                raise RuntimeError('Alvo não foi observado nas células alcançáveis')
            rota = menor_rota(mapa, inicio, alvo)
            if rota is None:
                raise RuntimeError('Alvo observado, mas inacessível pelos caminhos mapeados')
            referencia = None
            if args.comparar:
                completo, inicio_ref, alvo_ref = no.mapa_completo()
                referencia = menor_rota(completo, inicio_ref, alvo_ref)
                if referencia is None or len(referencia) != len(rota):
                    raise RuntimeError('A rota mapeada diverge da rota ótima do mapa completo')
            saida = Path(args.saida)
            saida.parent.mkdir(parents=True, exist_ok=True)
            saida.write_text(json.dumps({'inicio_relativo': inicio, 'alvo_relativo': alvo,
                'celulas': [{'linha': p[0], 'coluna': p[1], 'valor': v} for p, v in sorted(mapa.items())],
                'movimentos_exploracao': movimentos, 'rota': rota,
                'comprimento_referencia': len(referencia) if referencia is not None else None},
                ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            print(f'Mapa salvo em {saida}; exploração: {movimentos} passos; rota: {len(rota)} passos.', flush=True)
            if referencia is not None:
                print(f'Comparação: rota do mapa completo também tem {len(referencia)} passos.', flush=True)
            nome = no.reiniciar()
            print(f'Mapa {nome} reiniciado. Reproduzindo rota: {rota}', flush=True)
            executar_rota(no, rota)
        print('Rota executada com sucesso.', flush=True)
    finally:
        no.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
