# PadBOX

Um soundboard gratuito para Windows. Aperte um botão (ou um atalho) e todo mundo na sua chamada do Discord, na live ou no jogo escuta, e seu microfone continua funcionando.

**Idiomas:** [English](README.md) · Português (Brasil)

![Janela principal do PadBox](docs/screenshot-pt.png)

## Recursos

- Botões de som com nome, cor e emoji à sua escolha (todos os emojis, e também as bandeiras de países).
- Atalhos globais, inclusive no teclado numérico e com combinações de teclas, que funcionam dentro do jogo.
- Arraste um botão sobre outro para trocar de lugar. Solte arquivos de áudio na janela para adicionar.
- Forma de onda de cada som: arraste as bordas para escolher onde ele começa e termina.
- Seu microfone e seus sons são misturados em um cabo de áudio virtual, e qualquer programa pode usá-lo como microfone.
- Botão "Ouvir" para escutar os sons também nos seus fones e um atalho para parar tudo.
- Português (Brasil) e inglês.

## Instalação

1. Baixe o `PadBox-Setup-<versão>.exe` na página de **Releases** e execute. Escolha o idioma.
2. Você precisa de um cabo de áudio virtual. O PadBox funciona com o [VB-CABLE](https://vb-audio.com/Cable/) (gratuito, donationware). O instalador explica como obter e como usar.
3. Abra o PadBox. No Discord, no OBS ou no jogo, escolha **CABLE Output (VB-Audio Virtual Cable)** como **microfone**.

Windows 10 / 11, 64 bits.

## Gerar o instalador a partir do código

Você precisa do Python 3.10+ no Windows.

```bat
CONSTRUIR.bat
```

Ele cria um ambiente virtual, gera o programa com o PyInstaller e o instalador com o [Inno Setup](https://jrsoftware.org/isinfo.php) (instalado pelo `winget` se faltar). O resultado fica em `dist\PadBox-Setup-1.0.0.exe`.

Para só rodar pelo código: dê dois cliques em `INSTALAR.bat` (uma vez) e depois em `PadBox.bat`.

O mesmo build roda no GitHub Actions (`.github/workflows/build.yml`) quando você envia uma tag como `v1.0.1`.

### Seus links de apoio

Abra `assets/donate.json` para definir o link do Ko-fi (`intl_url`) e o código Pix mostrados na tela de apoio. Troque o código Pix se você fizer um fork.

## Apoie o projeto

O PadBox é gratuito e feito por uma pessoa só (que tem gatos). Se ele te ajuda, você pode [pagar um café no Ko-fi](https://ko-fi.com/gaburkle). No Brasil, o Pix também funciona: abra a tela de apoio pelo botão da xícara no programa.

## Créditos e licenças

O PadBox usa a [Licença MIT](LICENSE). Os componentes de terceiros e suas licenças estão em [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Imagens de emoji: [Twemoji](https://github.com/jdecked/twemoji), CC BY 4.0. Fonte: Anton, SIL Open Font License.

O PadBox é um projeto independente e não tem ligação com a VB-Audio.
