"""Regras de uma noite. O mapa é imutável e os itens pertencem à partida."""
from copy import deepcopy

from data_map import ESTADO_INICIAL, mapa

ENCONTROS = {
    ('COZINHA', 'FATIA_DE_PIZZA'): ('chica_content', 'Chica', 'Chica aceita a fatia e volta ao palco.'),
    ('PIRATE_COVE', 'FAZZ_COIN'): ('foxy_content', 'Foxy', 'Foxy reconhece seu tesouro e abre a cortina.'),
    ('PALCO', 'GUITARRA'): ('bonnie_atraido', 'Bonnie', 'Bonnie volta ao palco. A oficina está livre.'),
    ('PALCO', 'INSTRUMENTO_MUSICAL'): ('freddy_content', 'Freddy', 'Freddy acompanha a melodia até o palco.'),
    ('BANHEIROS', 'INSTRUMENTO_MUSICAL'): ('freddy_content', 'Freddy', 'Freddy reconhece a música. Você o guia de volta ao palco.'),
}
OBJETIVOS = ('chica_content', 'foxy_content', 'bonnie_atraido', 'freddy_content')


def nova_noite():
    estado = deepcopy(ESTADO_INICIAL)
    estado['salas'] = {nome: {chave: list(sala[chave]) for chave in ('itens_visiveis', 'itens_escondidos')}
                       for nome, sala in mapa.items()}
    return estado


def pontuacao(estado, final=None):
    return (100 * sum(bool(estado[k]) for k in OBJETIVOS)
            + 250 * bool(estado['golden_freddy_invocado']) + (500 if final else 0))


def processar_comando(comando, estado, ranqueado=False):
    palavras = comando.lower().split()
    if not palavras:
        return
    verbo, *args = palavras
    local = estado['local_atual']
    sala = estado['salas'][local]
    inventario = estado['inventario']
    if verbo in ('godmode', 'pular'):
        if ranqueado:
            print('Os atalhos de desenvolvimento estão desativados nas partidas do MID Launcher.')
        else:
            for chave in OBJETIVOS:
                estado[chave] = True
            print('Atalho local ativado. Volte ao escritório para encerrar.')
    elif verbo == 'ir' and args:
        destino = mapa[local]['saidas'].get(args[0])
        if destino == 'PARTS_SERVICE' and not estado['bonnie_atraido']:
            print('Bonnie bloqueia a oficina. Ele está procurando sua guitarra no palco.')
        elif destino == 'SALA_SEGURA' and not estado['sala_segura_desbloqueada']:
            print('A porta secreta ainda está trancada.')
        elif destino:
            estado['local_atual'] = destino
        else:
            print('Essa saída não existe aqui.')
    elif verbo == 'analisar':
        itens = sala['itens_escondidos']
        print('Você encontrou ' + ', '.join(itens) + '.' if itens else 'Você já examinou este local.')
        sala['itens_visiveis'].extend(itens)
        itens.clear()
    elif verbo == 'pegar':
        item = '_'.join(args).upper()
        if item in sala['itens_visiveis']:
            sala['itens_visiveis'].remove(item)
            inventario.append(item)
            print('Você guardou ' + item + '.')
        else:
            print('Procure um item visível nesta sala.')
    elif verbo == 'usar':
        nome = args[:args.index('em')] if 'em' in args else args
        item = '_'.join(nome).upper()
        encontro = ENCONTROS.get((local, item))
        if item not in inventario:
            print('Esse item não está no inventário.')
        elif encontro:
            chave, personagem, mensagem = encontro
            estado[chave] = True
            estado['animatronics_no_palco'].append(personagem)
            inventario.remove(item)
            print(mensagem)
        elif item == 'PELUCIA_FREDBEAR' and local == 'PARTS_SERVICE':
            inventario.remove(item)
            estado['golden_freddy_invocado'] = True
            print('O monitor da oficina pisca. Uma quinta criança sorri. Volte ao escritório.')
        else:
            print('Nada acontece aqui.')
    elif verbo == 'digitar':
        if args != ['1985'] or local not in ('HALL_BANHEIROS', 'SALA_SEGURA'):
            print('O código não abriu nada.')
        elif local == 'HALL_BANHEIROS':
            estado['sala_segura_desbloqueada'] = True
            print('A passagem se abriu. Use a saída secreta.')
        elif not estado.get('cofre_aberto'):
            estado['cofre_aberto'] = True
            inventario.append('PELUCIA_FREDBEAR')
            print('Dentro do cofre está a pelúcia de Fredbear. A etiqueta diz “Oficina / CAM 5”.')
        else:
            print('O cofre já está aberto.')
    elif comando == 'finalizar turno':
        if local != 'ESCRITORIO':
            print('Volte ao escritório para finalizar o turno.')
        elif estado['golden_freddy_invocado']:
            print('FINAL SECRETO — Cinco crianças foram brincar.')
            return 'secreto'
        elif all(estado[k] for k in OBJETIVOS):
            print('FINAL PADRÃO — Quatro crianças foram brincar.')
            return 'padrao'
        else:
            print('A noite continua. Ainda há animatrônicos fora do palco.')
    elif verbo == 'observar':
        print(mapa[local]['descricao'])
    elif verbo == 'inventario':
        print(', '.join(inventario) or 'Inventário vazio.')
    elif verbo == 'ajuda':
        print('Use o número de uma ação ou escreva ir, analisar, pegar, usar, digitar, observar, inventario, finalizar turno ou sair.')
    else:
        print('Comando desconhecido. Digite ajuda.')
