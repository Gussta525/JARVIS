# Jarvis migrado para OpenJarvis

O perfil preserva a configuração do Nemotron, o nome e o estilo Jarvis, a conversa por voz e as ações básicas do computador. A resposta falada usa Kokoro local com voz brasileira; na primeira fala, o modelo de voz pode ser baixado. O aplicativo usa a interface de chat do OpenJarvis, com botão de microfone.

## Configuração e inicialização

1. Instale Git, Node.js 22 ou superior, `uv` e o OpenJarvis Desktop para Windows.
2. Copie `.env.example` para `.env` e coloque uma chave NVIDIA nova na linha `NIM_API_KEY=`. A chave antiga foi removida porque apareceu em uma conversa; não a reutilize.
3. Gere o lançador com `uv run --extra desktop-launcher pyinstaller --noconfirm Jarvis.spec`.
4. Execute `dist/Jarvis.exe`. Ele inicia o servidor e o escutador em segundo plano; o ícone J fica na área de notificação. Ao ouvir “Hey Jarvis”, abre o aplicativo desktop. No ícone, escolha **Parar Jarvis** para encerrar.

Na primeira inicialização, o `uv` prepara o ambiente Python e o OpenJarvis instala o frontend. Os modelos locais de transcrição Whisper e de fala Kokoro podem ser baixados no primeiro uso.

## O que foi migrado

- Nemotron 3.5 Super pela NVIDIA NIM.
- Aplicativo desktop Windows do OpenJarvis; não precisa abrir navegador.
- Reconhecimento de fala local com Faster Whisper em português.
- Resposta falada localmente pelo Kokoro, com voz brasileira em português.
- Memória, pesquisa na web e ferramentas de programação do OpenJarvis.
- Ferramenta `jarvis_system` para abrir aplicativos permitidos, ler data e hora, consultar CPU/RAM/disco e listar processos que mais consomem RAM.
- Controle do volume do Windows por porcentagem, subir/descer e silenciar/ativar.
- Ativação local por voz “Hey Jarvis”, que abre a interface desktop.
- `WORKSPACE_PATH` e `ENABLE_SYSTEM_ACTIONS` do `.env` antigo são preservados; ações locais ficam desativadas se `ENABLE_SYSTEM_ACTIONS=false`.

Desligamento e reinicialização exigem confirmação. Shell e escrita de arquivos continuam sujeitos às confirmações do OpenJarvis e ficam limitados à pasta deste projeto.
