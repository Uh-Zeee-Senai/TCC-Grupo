# data_map.py

# =========================================================================
# 1. MAPEAMENTO DE LOCALIZAÇÕES (mapa)
# =========================================================================

mapa = {
    'ESCRITORIO': {
        'descricao': "Você está no Escritório. Duas portas estão abertas. Há uma CAIXA DE PIZZA na mesa.",
        'saidas': {'oeste': 'CORREDOR_OESTE', 'leste': 'CORREDOR_LESTE'},
        'itens_visiveis': [],
        'itens_escondidos': ['FATIA_DE_PIZZA'] 
    },
    'CORREDOR_OESTE': {
        'descricao': "Corredor Oeste (CAM 2A/2B). Passos pesados na escuridão. Um forte cheiro químico vem da SALA_LIMPEZA.",
        'saidas': {'leste': 'ESCRITORIO', 'oeste': 'SALA_LIMPEZA', 'sul': 'SALAO_PRINCIPAL_B'},
        'itens_visiveis': [],
        'itens_escondidos': []
    },
    'CORREDOR_LESTE': {
        'descricao': "Corredor Leste (CAM 4A/4B). A luz pisca. Um folheto desbotado no quadro de avisos tem a manchete: **'Desaparecimento em 1985'**.",
        'saidas': {'oeste': 'ESCRITORIO', 'sul': 'SALAO_PRINCIPAL_B'},
        'itens_visiveis': [],
        'itens_escondidos': []
    },
    'SALA_LIMPEZA': {
        'descricao': "Sala de Limpeza (CAM 3). Cheira a produtos químicos. O braço de uma guitarra aparece por trás dos uniformes.",
        'saidas': {'leste': 'CORREDOR_OESTE'},
        'itens_visiveis': [],
        'itens_escondidos': ['GUITARRA'] 
    },
    'SALAO_PRINCIPAL_B': {
        'descricao': "Salão Principal Traseiro (B). Um grande 'hub' ligando várias áreas. Sob uma das MESAS, algo brilha.",
        'saidas': {
            'oeste': 'CORREDOR_OESTE', 
            'leste': 'CORREDOR_LESTE', 
            'norte': 'PIRATE_COVE', 
            'sul': 'COZINHA', 
            'frente': 'SALAO_PRINCIPAL_A'
        },
        'itens_visiveis': [],
        'itens_escondidos': ['FAZZ_COIN'] 
    },
    'PIRATE_COVE': {
        'descricao': "Pirate Cove (CAM 1C). Foxy está parado, mas com a cortina aberta, esperando. Ele quer seu tesouro.",
        'saidas': {'sul': 'SALAO_PRINCIPAL_B'}, 
        'personagem': 'FOXY',
        'itens_visiveis': [],
        'itens_escondidos': []
    },
    'COZINHA': {
        'descricao': "Cozinha (CAM 6). Escura. CHICA está aqui, bloqueando a geladeira.",
        'saidas': {'norte': 'SALAO_PRINCIPAL_B'},
        'personagem': 'CHICA',
        'itens_visiveis': [],
        'itens_escondidos': [] 
    },
    'SALAO_PRINCIPAL_A': {
        'descricao': "Salão Principal Frontal (A). Você está de frente para o palco. A porta para Parts & Service parece bloqueada.",
        'saidas': {'sul': 'SALAO_PRINCIPAL_B', 'norte': 'PALCO', 'oeste': 'PARTS_SERVICE', 'leste': 'HALL_BANHEIROS'},
        'itens_visiveis': [],
        'itens_escondidos': []
    },
    'PALCO': {
        'descricao': "Palco (CAM 1A). Um suporte vazio tem o nome de Bonnie. O microfone de Freddy continua ligado.",
        'saidas': {'sul': 'SALAO_PRINCIPAL_A'},
        'itens_visiveis': [], 
        'itens_escondidos': []
    },
    'PARTS_SERVICE': {
        'descricao': "Parts & Service (CAM 5). Entre caixas de peças, uma caixinha de música toca sozinha.",
        'saidas': {'leste': 'SALAO_PRINCIPAL_A'},
        'itens_visiveis': [],
        'itens_escondidos': ['INSTRUMENTO_MUSICAL']
    },
    'HALL_BANHEIROS': {
        'descricao': "Você está no corredor dos Banheiros. Há uma porta (BANHEIROS) e uma porta camuflada. O teclado pede o ano da manchete no corredor leste.",
        'saidas': {'oeste': 'SALAO_PRINCIPAL_A', 'norte': 'BANHEIROS', 'secreta': 'SALA_SEGURA'},
        'itens_visiveis': [],
        'itens_escondidos': []
    },
    'BANHEIROS': {
        'descricao': "O Banheiro Masculino. FREDDY está aqui, incomodado e procurando algo.",
        'saidas': {'sul': 'HALL_BANHEIROS'},
        'personagem': 'FREDDY_PROCURANDO',
        'itens_visiveis': [],
        'itens_escondidos': [] 
    },
    'SALA_SEGURA': {
        'descricao': "A Sala Segura está escura e úmida. O tempo aqui parou. Em cima da prateleira há um cofre. Na tampa, o mesmo ano da porta.",
        'saidas': {'saida_secreta': 'HALL_BANHEIROS'}, 
        'itens_visiveis': [],
        'itens_escondidos': []
    }
}


# =========================================================================
# 2. ESTADO INICIAL DO JOGO (ESTADO_INICIAL)
# =========================================================================

ESTADO_INICIAL = {
    'inventario': [], 
    'local_atual': 'ESCRITORIO',
    
    # Estados de Conteúdo/Satisfação dos Animatrônicos
    'chica_content': False,
    'bonnie_atraido': False, 
    'freddy_content': False,
    'foxy_content': False,
    
    # Rastreia quem está no palco (após ser pacificado)
    'animatronics_no_palco': [],
    
    # Estados do Final Secreto
    'sala_segura_desbloqueada': False,
    'golden_freddy_invocado': False,
}