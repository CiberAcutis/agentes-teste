# Fluxo de 3 Agentes com API Real (`agentes.py`)

Aplicação desktop em Python com interface gráfica (`tkinter`) que simula um pipeline colaborativo de **3 agentes** conectados à API do Gemini (`gemini-2.5-flash`) para transformar um pedido inicial em tópicos estruturados, uma página HTML5 simples e uma revisão com aprovação humana.

## Como funciona o fluxo

1. **Coletor (25%):** extrai até 8 tópicos essenciais do pedido inicial sem inventar dados externos, marcando lacunas com `[A DEFINIR]`.
2. **Organizador (50%):** gera uma página HTML5 simples e responsiva em português, com CSS embutido em `<style>`, baseada apenas nos tópicos coletados e evitando dados pessoais, telefones ou preços inventados.
3. **Revisor (75%):** avalia clareza, coerência com o pedido e ausência de informações inventadas ou dados sensíveis, pausando o fluxo para decisão humana.
4. **Aprovação ou Ajuste:**
   - **Aprovar Resultado:** leva o progresso a **100%** e libera o salvamento do arquivo.
   - **Pedir Ajuste:** envia o motivo informado para o **Organizador** refazer o HTML e retorna ao **Revisor** (progresso volta a **50%** durante a atualização).

## Estados visuais e animação

O `Canvas` exibe a barra de progresso animada, a **Bancada de Trabalho** e os três agentes (**Coletor**, **Organizador** e **Revisor**) movimentando-se suavemente entre suas posições e mudando de cor conforme o estado:

- `espera` (`#94A3B8` — cinza)
- `trabalhando` (`#2563EB` — azul)
- `concluido` (`#16A34A` — verde)
- `aguardando` (`#D97706` — laranja)
- `ajuste` (`#DC2626` — vermelho)

## Pré-requisitos e execução

- **Python 3.10+** com `tkinter` disponível (usa apenas bibliotecas da biblioteca padrão do Python, como `urllib.request`, `threading`, `json` e `tkinter`).
- Uma chave de API do Gemini configurada na variável de ambiente `GEMINI_API_KEY` ou digitada diretamente no campo superior da janela.

### Configurando `GEMINI_API_KEY`

**Linux / macOS:**
```bash
export GEMINI_API_KEY="sua_chave_aqui"
python agentes.py
```

**Windows (PowerShell):**
```powershell
$env:GEMINI_API_KEY="sua_chave_aqui"
python agentes.py
```

## Botões na interface

- **Rodar Fluxo:** inicia o pipeline com o pedido informado.
- **Aprovar Resultado:** conclui o fluxo em 100% e habilita o salvamento.
- **Pedir Ajuste:** solicita uma nova versão do HTML ao Organizador com base no campo *Motivo do ajuste*.
- **Salvar Resultado:** abre a janela para salvar o código gerado em `.html` (envolvendo em estrutura HTML5 básica se necessário) ou `.txt`.
- **Limpar / Resetar:** retorna os agentes e a barra para o estado inicial quando o fluxo não está em execução.