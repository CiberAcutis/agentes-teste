import json
import os
import threading
import tkinter as tk
from tkinter import filedialog, scrolledtext
import urllib.error
import urllib.request


CORES_ESTADO = {
    "espera": "#94A3B8",      # cinza (parado)
    "trabalhando": "#2563EB", # azul (em ação)
    "concluido": "#16A34A",   # verde (etapa pronta)
    "aguardando": "#D97706",  # laranja (esperando sua aprovação)
    "ajuste": "#DC2626",      # vermelho (ajuste solicitado / erro)
}

MODELO_PADRAO = "gemini-2.5-flash"


def chamar_api_gemini(instrucao_sistema: str, prompt_usuario: str, api_key: str) -> tuple[str, bool]:
    """
    Envia uma requisição para a API do Gemini.
    Retorna (texto_resposta, sucesso).
    """
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{MODELO_PADRAO}:generateContent?key={api_key}"
    )

    payload = {
        "systemInstruction": {
            "parts": [{"text": instrucao_sistema}]
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt_usuario}]
            }
        ],
    }

    dados = json.dumps(payload).encode("utf-8")
    requisicao = urllib.request.Request(
        url,
        data=dados,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(requisicao, timeout=45) as resposta:
            corpo = json.loads(resposta.read().decode("utf-8"))
            candidatos = corpo.get("candidates", [])
            if not candidatos:
                return "[Sem resposta retornada pelo modelo]", False
            partes = candidatos[0].get("content", {}).get("parts", [])
            textos = [p.get("text", "") for p in partes if "text" in p]
            texto_final = "\n".join(textos).strip()
            if not texto_final:
                return "[Resposta vazia]", False
            return texto_final, True
    except urllib.error.HTTPError as e:
        detalhe = e.read().decode("utf-8", errors="replace")
        return f"[Erro HTTP {e.code} na API: {detalhe[:300]}]", False
    except Exception as e:
        return f"[Erro de conexão com a API: {e}]", False


class SimuladorAgentesAPI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Fluxo de 3 Agentes com API Real (Redefinido)")
        self.root.geometry("780x730")
        self.root.minsize(720, 650)

        chave_env = os.environ.get("GEMINI_API_KEY", "").strip()

        # Linha superior: chave opcional na tela (usa GEMINI_API_KEY se estiver vazia)
        chave_frame = tk.Frame(root)
        chave_frame.pack(fill="x", padx=14, pady=(10, 2))
        tk.Label(chave_frame, text="Chave da API (opcional se já definiu GEMINI_API_KEY):", font=("Arial", 9, "bold")).pack(anchor="w")
        self.entrada_chave = tk.Entry(chave_frame, font=("Arial", 9), show="*")
        self.entrada_chave.pack(fill="x")
        if not chave_env:
            self.entrada_chave.focus_set()

        # Entrada do pedido inicial
        tk.Label(root, text="Pedido / Tema inicial:", font=("Arial", 10, "bold")).pack(anchor="w", padx=14, pady=(8, 2))
        self.entrada_pedido = tk.Entry(root, font=("Arial", 10))
        self.entrada_pedido.pack(fill="x", padx=14)
        self.entrada_pedido.insert(
            0,
            "Crie um resumo e estrutura inicial para um site de uma padaria artesanal de pães e bolos."
        )

        # Canvas com barra de progresso, bancada e 3 agentes
        self.canvas = tk.Canvas(
            root, width=752, height=220, bg="#F8FAFC",
            highlightthickness=1, highlightbackground="#CBD5E1"
        )
        self.canvas.pack(padx=14, pady=(10, 6))

        self.barra_x0 = 155
        self.barra_y0 = 14
        self.barra_x1 = 597
        self.barra_y1 = 32
        self.barra_largura_max = self.barra_x1 - self.barra_x0

        self.canvas.create_rectangle(
            self.barra_x0, self.barra_y0, self.barra_x1, self.barra_y1,
            fill="#E2E8F0", outline="#94A3B8", width=1
        )
        self.barra_preenchida = self.canvas.create_rectangle(
            self.barra_x0, self.barra_y0, self.barra_x0, self.barra_y1,
            fill="#2563EB", outline=""
        )
        self.barra_texto = self.canvas.create_text(
            (self.barra_x0 + self.barra_x1) / 2, (self.barra_y0 + self.barra_y1) / 2,
            text="Progresso do fluxo: 0%", fill="#0F172A", font=("Arial", 8, "bold")
        )

        self.canvas.create_rectangle(250, 44, 502, 106, fill="#EFF6FF", outline="#93C5FD", dash=(4, 2))
        self.canvas.create_text(376, 58, text="BANCADA DE TRABALHO", font=("Arial", 9, "bold"), fill="#1E40AF")

        self.agentes = {}
        self._criar_agente("coletor", "COLETOR", x=150, y=176)
        self._criar_agente("organizador", "ORGANIZADOR", x=376, y=176)
        self._criar_agente("revisor", "REVISOR", x=602, y=176)

        self.status_label = tk.Label(
            root,
            text="Estado: pronto" if chave_env else "Estado: informe uma chave válida ou GEMINI_API_KEY.",
            font=("Arial", 10, "bold"),
            fg="#0F172A" if chave_env else "#B91C1C"
        )
        self.status_label.pack(pady=2)

        # Campo de motivo do ajuste
        tk.Label(
            root,
            text="Motivo do ajuste (usado quando você clicar em 'Pedir Ajuste'):",
            font=("Arial", 9, "bold")
        ).pack(anchor="w", padx=14, pady=(4, 2))
        self.entrada_ajuste = tk.Entry(root, font=("Arial", 10))
        self.entrada_ajuste.pack(fill="x", padx=14)
        self.entrada_ajuste.insert(0, "Deixe os textos mais curtos e inclua uma seção de horários de fornada.")

        # Botões de controle
        botoes_frame = tk.Frame(root)
        botoes_frame.pack(pady=8)

        self.btn_iniciar = tk.Button(botoes_frame, text="Rodar Fluxo", command=self.iniciar_fluxo, width=13)
        self.btn_iniciar.grid(row=0, column=0, padx=4)

        self.btn_aprovar = tk.Button(
            botoes_frame, text="Aprovar Resultado", command=self.aprovar_fluxo, state="disabled", width=15
        )
        self.btn_aprovar.grid(row=0, column=1, padx=4)

        self.btn_ajustar = tk.Button(
            botoes_frame, text="Pedir Ajuste", command=self.pedir_ajuste, state="disabled", width=13
        )
        self.btn_ajustar.grid(row=0, column=2, padx=4)

        self.btn_salvar = tk.Button(
            botoes_frame, text="Salvar Resultado", command=self.salvar_resultado, state="disabled", width=14
        )
        self.btn_salvar.grid(row=0, column=3, padx=4)

        self.btn_resetar = tk.Button(botoes_frame, text="Limpar / Resetar", command=self.resetar, width=14)
        self.btn_resetar.grid(row=0, column=4, padx=4)

        # Área de saída dos agentes
        tk.Label(root, text="Saída dos agentes:", font=("Arial", 10, "bold")).pack(anchor="w", padx=14)
        self.saida_texto = scrolledtext.ScrolledText(root, height=11, font=("Consolas", 9), wrap=tk.WORD)
        self.saida_texto.pack(fill="both", expand=True, padx=14, pady=(2, 12))

        # Dados do fluxo em memória
        self.pedido_atual = ""
        self.pontos_coletor = ""
        self.rascunho_organizador = ""
        self.parecer_revisor = ""
        self.ocupado = False

        self.progresso_atual = 0.0
        self.progresso_alvo = 0.0
        self._animar_todos()

    def _criar_agente(self, chave: str, nome: str, x: float, y: float) -> None:
        ret = self.canvas.create_rectangle(
            x - 58, y - 22, x + 58, y + 22,
            fill=CORES_ESTADO["espera"], outline="#1E293B", width=2
        )
        txt = self.canvas.create_text(
            x, y, text=f"{nome}\n(espera)", fill="white",
            font=("Arial", 8, "bold"), justify="center"
        )
        self.agentes[chave] = {
            "nome": nome, "ret": ret, "txt": txt,
            "x": x, "y": y, "base_x": x, "base_y": y, "alvo_x": x, "alvo_y": y,
        }

    def _atualizar_agente(self, chave: str, estado: str, alvo_x: float, alvo_y: float) -> None:
        ag = self.agentes[chave]
        ag["alvo_x"] = alvo_x
        ag["alvo_y"] = alvo_y
        self.canvas.itemconfig(ag["ret"], fill=CORES_ESTADO[estado])
        self.canvas.itemconfig(ag["txt"], text=f"{ag['nome']}\n({estado})")

    def _definir_progresso(self, valor: float) -> None:
        self.progresso_alvo = max(0.0, min(1.0, valor))

    def _set_botoes_revisao(self, ativo: bool) -> None:
        estado = "normal" if ativo else "disabled"
        self.btn_aprovar.config(state=estado)
        self.btn_ajustar.config(state=estado)

    def _registrar_log(self, titulo: str, conteudo: str) -> None:
        self.saida_texto.insert(tk.END, f"=== {titulo} ===\n{conteudo}\n\n")
        self.saida_texto.see(tk.END)

    def _obter_chave_valida(self) -> str | None:
        chave_digitada = self.entrada_chave.get().strip()
        chave_env = os.environ.get("GEMINI_API_KEY", "").strip()
        chave = chave_digitada or chave_env

        if not chave or chave == "sua_chave_aqui":
            self.status_label.config(
                text="Informe uma chave válida no campo ou em GEMINI_API_KEY.", fg="#B91C1C"
            )
            self._registrar_log(
                "CHAVE NÃO CONFIGURADA",
                "Nenhuma chave válida foi encontrada. Preencha o campo superior ou defina GEMINI_API_KEY."
            )
            return None
        self.status_label.config(fg="#0F172A")
        return chave

    def _falhar_etapa(self, agente_chave: str, mensagem_erro: str) -> None:
        self._atualizar_agente(agente_chave, "ajuste", 376, 86)
        self._registrar_log(f"ERRO EM {agente_chave.upper()}", mensagem_erro)
        self.status_label.config(text="Estado: interrompido por erro na resposta da API.", fg="#B91C1C")
        self._set_botoes_revisao(False)
        self.btn_iniciar.config(state="normal")
        self.ocupado = False

    def iniciar_fluxo(self) -> None:
        if self.ocupado:
            return
        pedido = self.entrada_pedido.get().strip()
        if not pedido:
            self.status_label.config(text="Digite um pedido ou tema inicial.", fg="#B91C1C")
            return
        chave = self._obter_chave_valida()
        if not chave:
            return

        self.saida_texto.delete("1.0", tk.END)
        self.pedido_atual = pedido
        self.pontos_coletor = ""
        self.rascunho_organizador = ""
        self.parecer_revisor = ""
        self._set_botoes_revisao(False)
        self.btn_salvar.config(state="disabled")
        self.btn_iniciar.config(state="disabled")
        self.ocupado = True

        for ag_chave, ag in self.agentes.items():
            self._atualizar_agente(ag_chave, "espera", ag["base_x"], ag["base_y"])

        threading.Thread(target=self._executar_pipeline_completo, args=(chave,), daemon=True).start()

    def _executar_pipeline_completo(self, chave: str) -> None:
        # 1. Coletor (25%)
        self.root.after(0, lambda: [
            self._definir_progresso(0.25),
            self._atualizar_agente("coletor", "trabalhando", 376, 86),
            self.status_label.config(text="Estado: Coletor extraindo pontos principais (25%)...", fg="#0F172A")
        ])
        texto_coletor, ok_coletor = chamar_api_gemini(
            instrucao_sistema=(
                "Você é o Agente Coletor. Extraia até 8 tópicos essenciais do pedido do usuário, "
                "sem inventar dados externos. Marque lacunas com [A DEFINIR]."
            ),
            prompt_usuario=self.pedido_atual,
            api_key=chave,
        )
        if not ok_coletor:
            self.root.after(0, lambda err=texto_coletor: self._falhar_etapa("coletor", err))
            return

        self.pontos_coletor = texto_coletor
        self.root.after(0, lambda txt=self.pontos_coletor: [
            self._registrar_log("1. COLETOR", txt),
            self._atualizar_agente("coletor", "concluido", 150, 176),
        ])

        # 2. Organizador gera HTML simples (50%)
        self.root.after(0, lambda: [
            self._definir_progresso(0.50),
            self._atualizar_agente("organizador", "trabalhando", 376, 86),
            self.status_label.config(text="Estado: Organizador gerando rascunho HTML (50%)...", fg="#0F172A")
        ])
        texto_org, ok_org = chamar_api_gemini(
            instrucao_sistema=(
                "Você é o Agente Organizador. Crie uma página HTML5 simples e responsiva em português, "
                "com CSS embutido no <style>, baseada apenas nos tópicos coletados. "
                "Não inclua dados pessoais reais, telefones ou preços inventados; use [A DEFINIR] quando faltar dado. "
                "Retorne apenas o código HTML."
            ),
            prompt_usuario=f"Pedido original: {self.pedido_atual}\n\nTópicos coletados:\n{self.pontos_coletor}",
            api_key=chave,
        )
        if not ok_org:
            self.root.after(0, lambda err=texto_org: self._falhar_etapa("organizador", err))
            return

        self.rascunho_organizador = texto_org
        self.root.after(0, lambda txt=self.rascunho_organizador: [
            self._registrar_log("2. ORGANIZADOR (HTML)", txt),
            self._atualizar_agente("organizador", "concluido", 376, 176),
        ])

        # 3. Revisor (75% -> pausa para revisão humana)
        self._rodar_revisor(chave)

    def _rodar_revisor(self, chave: str) -> None:
        self.root.after(0, lambda: [
            self._definir_progresso(0.75),
            self._atualizar_agente("revisor", "trabalhando", 376, 86),
            self.status_label.config(text="Estado: Revisor conferindo a proposta (75%)...", fg="#0F172A")
        ])
        texto_rev, ok_rev = chamar_api_gemini(
            instrucao_sistema=(
                "Você é o Agente Revisor. Avalie clareza, coerência com o pedido e ausência de "
                "informações inventadas ou dados sensíveis. Aponte pontos de atenção de forma objetiva."
            ),
            prompt_usuario=f"Pedido original: {self.pedido_atual}\n\nProposta:\n{self.rascunho_organizador}",
            api_key=chave,
        )
        if not ok_rev:
            self.root.after(0, lambda err=texto_rev: self._falhar_etapa("revisor", err))
            return

        self.parecer_revisor = texto_rev
        self.root.after(0, lambda txt=self.parecer_revisor: [
            self._registrar_log("3. REVISOR", txt),
            self._atualizar_agente("revisor", "aguardando", 376, 86),
            self._set_botoes_revisao(True),
            self.status_label.config(text="Estado: pausado em 75%. Aprove ou peça ajuste.", fg="#0F172A"),
        ])
        self.ocupado = False

    def pedir_ajuste(self) -> None:
        if self.ocupado:
            return
        chave = self._obter_chave_valida()
        if not chave:
            return

        motivo = self.entrada_ajuste.get().strip() or "Melhore a clareza e ajuste os detalhes."
        self._set_botoes_revisao(False)
        self.ocupado = True

        self._definir_progresso(0.50)
        self._atualizar_agente("revisor", "ajuste", 602, 176)
        self._atualizar_agente("organizador", "trabalhando", 376, 86)
        self.status_label.config(
            text="Estado: ajuste solicitado. Barra voltou a 50% para o Organizador.", fg="#0F172A"
        )
        self._registrar_log("AJUSTE SOLICITADO", motivo)

        threading.Thread(target=self._refazer_e_revisar, args=(chave, motivo), daemon=True).start()

    def _refazer_e_revisar(self, chave: str, motivo: str) -> None:
        texto_org, ok_org = chamar_api_gemini(
            instrucao_sistema=(
                "Você é o Agente Organizador. Atualize a página HTML5 simples mantendo o CSS embutido, "
                "aplicando o ajuste pedido pelo usuário sem inventar fatos nem adicionar dados pessoais. "
                "Retorne apenas o código HTML."
            ),
            prompt_usuario=(
                f"Pedido original: {self.pedido_atual}\n\n"
                f"Tópicos coletados:\n{self.pontos_coletor}\n\n"
                f"HTML anterior:\n{self.rascunho_organizador}\n\n"
                f"Ajuste pedido: {motivo}"
            ),
            api_key=chave,
        )
        if not ok_org:
            self.root.after(0, lambda err=texto_org: self._falhar_etapa("organizador", err))
            return

        self.rascunho_organizador = texto_org
        self.root.after(0, lambda txt=self.rascunho_organizador: [
            self._registrar_log("2. ORGANIZADOR (HTML AJUSTADO)", txt),
            self._atualizar_agente("organizador", "concluido", 376, 176),
        ])
        self._rodar_revisor(chave)

    def aprovar_fluxo(self) -> None:
        if self.ocupado:
            return
        self._set_botoes_revisao(False)
        self._definir_progresso(1.0)
        self._atualizar_agente("revisor", "concluido", 602, 176)
        self.status_label.config(text="Estado: fluxo aprovado e concluído por você (100%)!", fg="#15803D")
        self.btn_iniciar.config(state="normal")
        self.btn_salvar.config(state="normal")
        self._registrar_log("FINALIZADO", "Resultado aprovado pelo usuário.")

    def salvar_resultado(self) -> None:
        if not self.rascunho_organizador:
            return
        caminho = filedialog.asksaveasfilename(
            title="Salvar página ou proposta",
            defaultextension=".html",
            filetypes=[("Arquivo HTML", "*.html"), ("Arquivo de texto", "*.txt"), ("Todos os arquivos", "*.*")],
        )
        if not caminho:
            return

        limpo = self.rascunho_organizador.strip()
        if limpo.startswith("```"):
            linhas = [linha for linha in limpo.splitlines() if not linha.strip().startswith("```")]
            limpo = "\n".join(linhas).strip()

        eh_html_completo = limpo.lower().startswith(("<!doctype html", "<html"))

        if caminho.lower().endswith(".html") and not eh_html_completo:
            conteudo = (
                "<!DOCTYPE html>\n<html lang='pt-BR'>\n<head>\n<meta charset='utf-8'>\n"
                "<title>Página Gerada</title>\n</head>\n<body>\n<pre>\n"
                f"{limpo}\n</pre>\n</body>\n</html>\n"
            )
        else:
            conteudo = limpo

        with open(caminho, "w", encoding="utf-8") as arq:
            arq.write(conteudo)
        self.status_label.config(text=f"Salvo em: {os.path.basename(caminho)}", fg="#15803D")

    def resetar(self) -> None:
        if self.ocupado:
            return
        self._set_botoes_revisao(False)
        self.btn_salvar.config(state="disabled")
        self.btn_iniciar.config(state="normal")
        self._definir_progresso(0.0)
        self.status_label.config(text="Estado: pronto para iniciar", fg="#0F172A")
        for chave, ag in self.agentes.items():
            self._atualizar_agente(chave, "espera", ag["base_x"], ag["base_y"])

    def _animar_todos(self) -> None:
        for ag in self.agentes.values():
            dx = ag["alvo_x"] - ag["x"]
            dy = ag["alvo_y"] - ag["y"]
            if abs(dx) > 0.5 or abs(dy) > 0.5:
                ag["x"] += dx * 0.18
                ag["y"] += dy * 0.18
                self.canvas.coords(
                    ag["ret"],
                    ag["x"] - 58, ag["y"] - 22, ag["x"] + 58, ag["y"] + 22
                )
                self.canvas.coords(ag["txt"], ag["x"], ag["y"])

        diff_prog = self.progresso_alvo - self.progresso_atual
        if abs(diff_prog) > 0.002:
            self.progresso_atual += diff_prog * 0.15
        else:
            self.progresso_atual = self.progresso_alvo

        largura_atual = self.barra_x0 + (self.barra_largura_max * self.progresso_atual)
        self.canvas.coords(self.barra_preenchida, self.barra_x0, self.barra_y0, largura_atual, self.barra_y1)
        percentual = int(round(self.progresso_atual * 100))
        cor_texto = "white" if percentual >= 55 else "#0F172A"
        self.canvas.itemconfig(self.barra_texto, text=f"Progresso do fluxo: {percentual}%", fill=cor_texto)

        self.root.after(20, self._animar_todos)


if __name__ == "__main__":
    janela = tk.Tk()
    app = SimuladorAgentesAPI(janela)
    janela.mainloop()