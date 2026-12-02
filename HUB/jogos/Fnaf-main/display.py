from data_map import mapa
from game_logic import OBJETIVOS


def exibir_menu(estado):
    local = estado['local_atual']
    sala = mapa[local]
    itens = estado['salas'][local]['itens_visiveis']
    inventario = estado['inventario']
    print(f"\n── {local.replace('_', ' ').title()}  ·  {sum(estado[k] for k in OBJETIVOS)}/4 no palco ──")
    print(sala['descricao'])
    print("Mochila · " + (', '.join(i.replace('_', ' ').lower() for i in inventario) or 'vazia'))
    acoes = [('Ir para ' + destino.replace('_', ' ').title(), 'ir ' + direcao)
             for direcao, destino in sala['saidas'].items()
             if destino != 'SALA_SEGURA' or estado['sala_segura_desbloqueada']]
    acoes.append(('Vasculhar a sala', 'analisar'))
    acoes.extend(('Pegar ' + item.replace('_', ' ').lower(), 'pegar ' + item) for item in itens)
    acoes.extend(('Usar ' + item.replace('_', ' ').lower(), 'usar ' + item) for item in inventario)
    if local == 'ESCRITORIO':
        acoes.append(('Finalizar turno', 'finalizar turno'))
    for i, (rotulo, _) in enumerate(acoes, 1):
        print(f'  {i:2}. {rotulo}')
    return {str(i): comando for i, (_, comando) in enumerate(acoes, 1)}
