import csv
import unittest
from pathlib import Path

from navegacao.algoritmos import DIRECOES, SENSORES, explorar, menor_rota, soma


class SimuladorFake:
    def __init__(self, linhas):
        self.mapa = {(i, j): valor for i, linha in enumerate(linhas) for j, valor in enumerate(linha)}
        self.inicio = next(p for p, v in self.mapa.items() if v == 'r')
        self.alvo = next(p for p, v in self.mapa.items() if v == 't')
        self.pos = self.inicio
        self.passos = 0

    def sensores(self):
        return {nome: self.mapa.get(soma(self.pos, delta), 'b') if soma(self.pos, delta) != self.inicio
                else 'f' for nome, delta in SENSORES.items()}

    def mover(self, direcao):
        destino = soma(self.pos, DIRECOES[direcao])
        if self.mapa.get(destino) not in ('f', 'r', 't'):
            raise AssertionError('Movimento inválido')
        self.pos = destino
        self.passos += 1


class TestesNavegacao(unittest.TestCase):
    def test_menor_rota_e_alvo_inalcancavel(self):
        mapa = {(0, 0): 'r', (0, 1): 'f', (0, 2): 't', (1, 0): 'f', (1, 1): 'f'}
        self.assertEqual(menor_rota(mapa, (0, 0), (0, 2)), ['right', 'right'])
        self.assertIsNone(menor_rota(mapa, (0, 0), (4, 4)))
        self.assertEqual(menor_rota(mapa, (0, 0), (0, 0)), [])

    def validar_exploracao(self, linhas):
        sim = SimuladorFake(linhas)
        referencia = menor_rota(sim.mapa, sim.inicio, sim.alvo)
        mapa, inicio, alvo, passos = explorar(sim.sensores, sim.mover)
        self.assertEqual(sim.pos, sim.inicio)
        self.assertEqual(passos, sim.passos)
        if referencia is None:
            self.assertTrue(alvo is None or menor_rota(mapa, inicio, alvo) is None)
            return
        self.assertIsNotNone(alvo)
        rota = menor_rota(mapa, inicio, alvo)
        self.assertIsNotNone(rota)
        self.assertEqual(len(rota), len(referencia))
        for direcao in rota:
            sim.mover(direcao)
        self.assertEqual(sim.pos, sim.alvo)

    def test_becos_e_ciclos(self):
        self.validar_exploracao(['bbbbbbb', 'brffftb', 'bfbfbfb', 'bfffffb', 'bbbbbbb'])

    def test_alvo_inalcancavel(self):
        self.validar_exploracao(['bbbbb', 'brbtb', 'bbbbb'])

    def test_alvo_na_frente_de_caminho(self):
        self.validar_exploracao(['bbbbbbb', 'brtfffb', 'bbbbbbb'])

    def test_mapas_fornecidos_quando_disponiveis(self):
        pasta = Path(__file__).resolve().parents[1] / '.local/simulador/src/cg/maps'
        if not pasta.exists():
            self.skipTest('Simulador local não está em .local/simulador')
        for arquivo in sorted(pasta.glob('*.csv')):
            with self.subTest(mapa=arquivo.name), arquivo.open(newline='') as arq:
                self.validar_exploracao(list(csv.reader(arq)))


if __name__ == '__main__':
    unittest.main()
