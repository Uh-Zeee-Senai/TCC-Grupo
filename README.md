# MID Launcher

O MID Launcher transforma um computador em uma estação de jogos compartilhada. A biblioteca fica aberta para exploração. Ao escolher **Jogar**, cada pessoa entra com o próprio nickname e senha. Fechar o jogo encerra aquela sessão e libera a estação para a próxima pessoa.

## Executar no Windows

Na pasta do projeto, abra **Iniciar-MID.cmd** ou execute `python HUB/main.py`. O launcher usa pywebview quando instalado. Também pode abrir como aplicativo do Edge ou Chrome pelo comando `python HUB/main.py --browser`. O modo navegador abre maximizado e o botão de tela cheia alterna o tamanho. No modo pywebview o launcher abre em tela cheia.

Para instalar em um ambiente novo, use Python 3.11 ou superior com Tk. Para o modo navegador, basta instalar pygame-ce para os dois arcades.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pygame-ce
.\.venv\Scripts\python.exe HUB/main.py --browser
```

Para usar a janela nativa, execute `.\.venv\Scripts\python.exe -m pip install -r HUB/requirements.txt`. No Windows esse modo utiliza WebView2. A aplicação inicia seu próprio servidor em 127.0.0.1 com porta dinâmica. O Laragon pode permanecer fechado.

## Organização do projeto

O código em uso fica em `HUB/`. Abra `Iniciar-MID.cmd` na raiz. O pacote completo para copiar a outro computador é `entrega/MID_Launcher.zip`. Os ZIPs anteriores ficam em `entrega/versoes-anteriores/`. O launcher mantém o diretório de dados das instalações anteriores.

## Primeiro acesso

Ao iniciar, o MID Launcher exibe o vídeo MID Launcher por cinco segundos enquanto carrega a biblioteca. O arquivo local é `HUB/media/abertura.mp4`, na versão QHD a 120 FPS. A imagem mantém a proporção da animação. Use **Ativar som** para ouvir a faixa original ou **Pular abertura** e **Esc** para entrar imediatamente. A abertura respeita a preferência de movimento reduzido e aparece uma vez por janela. Se o vídeo estiver indisponível, o salão continua acessível.

1. Em **Administração**, configure a conta do responsável pela estação. A senha administrativa exige pelo menos dez caracteres. Faça a configuração antes de liberar o equipamento.
2. Use **Criar conta** para cada jogador. O nickname tem entre 3 e 24 letras ASCII, números, hífen ou sublinhado. A senha de jogador aceita de 4 a 128 caracteres.
3. Escolha um jogo no **Salão de jogos** ou na **Biblioteca**. Na janela de login, **Ver meu progresso neste jogo** consulta o histórico daquela conta.
4. Abra **Rankings** para consultar posições por jogo e modo. O geral soma o melhor resultado de cada combinação de jogo e modo. No empate, o resultado alcançado primeiro tem prioridade. No cooperativo, os pontos da dupla pertencem à conta que abriu a partida.
5. Em **Painel e usuários**, o administrador consulta gráficos de 7, 30 ou 90 dias, atividade recente, tempo por jogo e situação das contas. As horas correspondem ao tempo com a partida aberta e incluem pausas.

## Jogos e regras de gravação

| Jogo | O que vai para o perfil | Como retomar |
| --- | --- | --- |
| Nitro Race | Recorde de pontos, corridas concluídas, melhor colocação e menor tempo por circuito | O grid relembra a última pista e mostra seu melhor tempo. Cada corrida começa na largada. |
| Fnaf Terminal | Sala, inventário, itens de cada ambiente, objetivos e finais descobertos | A próxima entrada continua a noite após o último comando que alterou o mundo. Terminar uma noite abre uma nova na próxima entrada. |
| DOOM-PAC | Recorde e checkpoint por modo com fase, pontos, vida, munição e arma | Escolha o mesmo modo para voltar ao início da última fase alcançada. |
| Space Invaders Coop | Recorde e checkpoint por modo com onda, pontos e vida dos participantes | Escolha o mesmo modo para retomar a onda. Derrotar o chefe abre o checkpoint seguinte. |
| Fnaf PWA | Histórico das aberturas e tempo no hub | O catálogo contém o endereço HTTPS do jogo. O progresso e o placar ficam sob controle do site externo. |

**Nitro Race.** Interlagos, Monte Carlo e Montreal disputam-se em três voltas. A passagem pelo grid inicia a cronometragem. Concluir rende 1.000 pontos e cada adversário superado vale mais 100. O resultado oferece nova tentativa de gravação se o hub não confirmar o envio.

**Fnaf Terminal.** Use o menu numerado ou escreva comandos como `analisar`, `pegar guitarra`, `usar guitarra`, `ir norte` e `sair`. Cada animatrônico acalmado vale 100 pontos. O encontro secreto vale 250 e finalizar o turno no escritório vale 500. A guitarra, a moeda, a caixa de música e a pista de 1985 permitem descobrir os dois finais. Atalhos de desenvolvimento ficam desativados em uma partida vinculada a um nickname.

**Arcades.** As teclas 1 e 2 selecionam solo ou cooperativo. P pausa a partida e F11 alterna tela cheia. Ao pausar ou fechar normalmente, o jogo envia os pontos alcançados. A retomada usa os pontos do início da fase e evita somar novamente o mesmo trecho. O fim de jogo limpa o checkpoint daquele modo e preserva o recorde. Um encerramento forçado recupera o último checkpoint confirmado. Fora do MID Launcher, os jogos Python ainda funcionam com seus mecanismos locais.

## Catálogo, áudio e serviços

O catálogo inicial está em `HUB/jogos.json`. Após a primeira execução, a administração gerencia os cadastros no SQLite. Excluir um cadastro também remove seus resultados e histórico mediante confirmação. Os arquivos originais dos jogos continuam no disco. Capas locais ficam em `HUB/capas/`. A ilustração de Interlagos foi gerada para o projeto e distribuída em WebP.

No salão, a seleção à direita troca a capa, o título, o botão de jogar e o ranking. Em telas menores, a seleção passa a uma faixa horizontal e a navegação lateral abre pelo menu. A busca aceita termos sem acento. As preferências de trilha e volume ficam registradas para a estação, e a música do hub pausa durante a partida.

| Serviço opcional | Configuração | Uso |
| --- | --- | --- |
| OpenAI | `OPENAI_API_KEY`, opcionalmente `OPENAI_MODEL` | Assistente de consulta à biblioteca pela Responses API. |
| RAWG | `RAWG_API_KEY` | Busca administrativa de jogos e imagens de referência. |
| Wikimedia Commons | Disponível sem chave | Busca administrativa de capas com autoria, licença e página de origem. |

As chaves ficam no ambiente do processo Python. Para informar uma chave no PowerShell sem registrá-la no histórico de comandos, execute o bloco abaixo na raiz do projeto.

```powershell
$orbitSecret = Read-Host 'Chave da OpenAI' -AsSecureString
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', $orbitSecret).Password
try {
    .\.venv\Scripts\python.exe HUB/main.py
} finally {
    Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue
}
```

O assistente recebe a pergunta e os metadados públicos do catálogo. Não possui ferramentas para alterar arquivos, contas, placares ou permissões. As capas aplicadas pelos provedores preservam os créditos. Confira as permissões da imagem na página de origem antes de distribuí-la.

## Dados, segurança e integração

O banco e os logs ficam em `%LOCALAPPDATA%\OrbitGameHub` no Windows. Uma instalação antiga em `HUB/data/hub.sqlite3` é copiada com o mecanismo de backup do SQLite na primeira abertura do novo diretório. A cópia original permanece no lugar. Para backup, feche o MID Launcher e copie a pasta de dados. A variável `ORBIT_DATA_DIR` seleciona uma pasta alternativa, inclusive para testes. Uma trava impede duas instâncias usando o mesmo banco. O catálogo da raiz serve como complemento legado apenas na importação inicial.

As consultas com entradas do usuário usam parâmetros SQL. Senhas usam PBKDF2-HMAC-SHA256 com salt individual e 600 mil iterações. O backend verifica privilégios administrativos, limita tentativas de login e invalida a sessão de jogo ao encerrar. A ponte de cada jogo HTML local só permite operações daquela partida. No modo Chromium, cada janela possui um perfil temporário e uma credencial própria, com verificação de origem, Host, método, tipo de conteúdo e tamanho das mensagens. Jogos externos abrem sem credencial do hub.

Para adaptar outro jogo Python, use o módulo `hub_sdk` disponibilizado pelo launcher e condicione a integração à presença de `HUB_SESSION_TOKEN`. Leia `load_progress()` ao abrir. Envie `save_result(progresso, pontos, "solo")` ou `"coop"` nos eventos de jogo. O progresso e o recorde são escritos em uma única transação. Respostas têm `ok` e `data` ou `error`. Uma falha na leitura do perfil deve preservar o save existente. O contrato HTML equivalente é `window.pywebview.api` com as operações `load_progress`, `save_progress`, `save_result` e `submit_score`. Janelas Chromium usam o adaptador servido em `/_hub/browser-bridge.js`.

A lista de integrações em `HUB/hub_core.py` associa cada entrada local aos modos de ranking que o jogo implementa. Ela distingue as adaptações do TCC de jogos novos cadastrados pelo administrador. Somente código local revisado deve ser cadastrado. Os scripts executam com as permissões do usuário do sistema operacional. A proteção do banco contra alterações diretas depende das permissões dessa conta. O ranking confia nas pontuações calculadas pelo jogo local.

## Validação

```powershell
python -m compileall -q HUB
python -m unittest discover -s HUB/tests -v
node HUB/tests/frontend.test.cjs
node --test HUB/tests/abertura.test.cjs
node --test HUB/tests/nitro.test.mjs
```

Os testes usam bancos temporários. Os arcades rodam seus loops Pygame com vídeo e áudio virtuais. Os cenários incluem coleta no labirinto, derrota do chefe, encerramento e retomada da fase, separação entre modos, troca de conta e ambos os finais do terminal. A suíte do Nitro dirige o carro pela linha de chegada e repete uma gravação após falha para conferir a contagem. Os testes do launcher exercitam navegação, seleção do destaque, filtros, bloqueio de ações, persistência e permissões.

Na estação de validação, conexões reais de cliente ao loopback foram bloqueadas pelo Windows. Os testes dos handlers HTTP rodaram em memória, e os dois testes dependentes de sockets foram pulados. A renderização nativa do navegador também ficou bloqueada nessa estação. Para homologar no computador de apresentação, confira a janela em tela cheia, o som nos alto-falantes, um controle físico e a troca de dois jogadores após fechar o jogo. As consultas pagas e os provedores externos foram exercitados com respostas simuladas.
