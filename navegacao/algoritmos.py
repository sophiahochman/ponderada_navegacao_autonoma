"""Busca de rotas e exploração; não depende do ROS."""
from collections import deque

DIRECOES = {'up': (-1, 0), 'down': (1, 0), 'left': (0, -1), 'right': (0, 1)}
INVERSA = {'up': 'down', 'down': 'up', 'left': 'right', 'right': 'left'}
SENSORES = {**DIRECOES, 'up_left': (-1, -1), 'up_right': (-1, 1),
            'down_left': (1, -1), 'down_right': (1, 1)}


def soma(p, delta):
    return p[0] + delta[0], p[1] + delta[1]


def menor_rota(mapa, inicio, alvo):
    """Devolve as direções da menor rota ou None se o alvo for inalcançável."""
    if mapa.get(inicio) not in ('f', 'r', 't') or mapa.get(alvo) not in ('f', 'r', 't'):
        return None
    fila, anterior = deque([inicio]), {inicio: None}
    while fila:
        atual = fila.popleft()
        if atual == alvo:
            rota = []
            while anterior[atual] is not None:
                atual, direcao = anterior[atual]
                rota.append(direcao)
            return rota[::-1]
        for direcao, delta in DIRECOES.items():
            proximo = soma(atual, delta)
            if proximo not in anterior and mapa.get(proximo) in ('f', 'r', 't'):
                anterior[proximo] = (atual, direcao)
                fila.append(proximo)
    return None


def explorar(ler_sensores, mover):
    """DFS iterativa com retrocesso, sem entrar no alvo. Origem relativa (0, 0)."""
    inicio = (0, 0)
    atual = inicio
    mapa = {inicio: 'f'}
    visitados = {inicio}
    pilha = []
    alvo = None
    movimentos = 0
    while True:
        observacao = ler_sensores()
        for nome, delta in SENSORES.items():
            valor = observacao[nome]
            if valor not in ('b', 'f', 't', 'r'):
                raise ValueError(f'Valor de sensor desconhecido: {valor!r}')
            pos = soma(atual, delta)
            mapa[pos] = 'f' if valor == 'r' else valor
            if valor == 't':
                if alvo is not None and alvo != pos:
                    raise ValueError('Mais de um alvo detectado')
                alvo = pos
        mapa[atual] = 'f'
        seguinte = next(((d, soma(atual, delta)) for d, delta in DIRECOES.items()
                          if mapa.get(soma(atual, delta)) == 'f'
                          and soma(atual, delta) not in visitados), None)
        if seguinte:
            direcao, destino = seguinte
            mover(direcao)
            movimentos += 1
            pilha.append(direcao)
            atual = destino
            visitados.add(atual)
        elif pilha:
            direcao = INVERSA[pilha.pop()]
            mover(direcao)
            movimentos += 1
            atual = soma(atual, DIRECOES[direcao])
        else:
            break
    return mapa, inicio, alvo, movimentos
