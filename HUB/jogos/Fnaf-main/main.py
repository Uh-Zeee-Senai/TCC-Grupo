"""Aventura de terminal. Cada comando que altera o mundo cria um checkpoint."""
from copy import deepcopy
import os

from display import exibir_menu
from game_logic import nova_noite, pontuacao, processar_comando


def main():
    sdk = None
    if os.environ.get('HUB_SESSION_TOKEN'):
        import hub_sdk as sdk
    estado = nova_noite()
    finais = []
    gravavel = False
    if sdk:
        resposta = sdk.load_progress()
        perfil = resposta.get('data', {}).get('progress', {})
        gravavel = resposta['ok'] and isinstance(perfil, dict) and perfil.get('version', 1) == 1
        if gravavel:
            finais = perfil.get('finais', [])
            estado = perfil.get('noite') or estado
        else:
            print('Perfil indisponível. O progresso anterior será preservado.')
    print("\nFIVE NIGHTS AT FREDDY'S  /  Plantão noturno")
    print('Vasculhe a pizzaria e retorne ao escritório para encerrar a noite.')
    if sdk:
        print(f"Em jogo · {sdk.player_name()}   |   Finais descobertos · {len(finais)}/2")
    pendente = False

    def salvar(final=None):
        nonlocal pendente
        if not gravavel:
            return
        dados = {'version': 1, 'finais': finais, 'noite': None if final else estado}
        pontos = pontuacao(estado, final)
        resposta = sdk.save_result(dados, pontos) if pontos else sdk.save_progress(dados)
        pendente = not resposta['ok']
        if pendente:
            print('Falha ao salvar no MID Launcher.')
        elif final:
            print(f'Resultado salvo no MID Launcher · {pontos} pontos.')

    while True:
        menu = exibir_menu(estado)
        try:
            entrada = input('\nEscolha uma ação ou digite um comando > ').strip().lower()
        except (EOFError, KeyboardInterrupt):
            entrada = 'sair'
        comando = menu.get(entrada, entrada).lower()
        if comando == 'sair':
            if pendente:
                salvar()
            return
        antes = deepcopy(estado)
        final = processar_comando(comando, estado, ranqueado=sdk is not None)
        if final:
            if final not in finais:
                finais.append(final)
            salvar(final)
            if pendente:
                salvar(final)
            return
        if estado != antes or pendente:
            salvar()


if __name__ == '__main__':
    main()
