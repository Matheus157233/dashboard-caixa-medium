import calendar
import hashlib
import time
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

st.set_page_config(page_title="CaixaViva", page_icon="💰", layout="wide",
                   initial_sidebar_state="expanded")

VERDE, VERMELHO = "#22c55e", "#ef4444"
WHATSAPP = "https://wa.me/5511941563832?text=Quero%20fazer%20upgrade%20do%20meu%20plano"


# ══════════════════════════════════════════════════════════════════════════════
#  CLIENTES E PLANOS  —  adicione/edite aqui
# ══════════════════════════════════════════════════════════════════════════════
def _h(s): return hashlib.sha256(s.encode()).hexdigest()

CLIENTES = {
    "demo_pro": {
        "senha_hash": _h("demo456"), "nome": "Empresa Demo Pro",
        "sheet_url": "https://docs.google.com/spreadsheets/d/1PbRowpdq9ejJ7DH9__Ligo3gbBAzkZGvUP_3nim8B4Q/export?format=csv&gid=0",
        "cor": "#16a34a", "plano": "profissional", "meta_mensal": 0,
        "admin": False,  # True mostra o painel de diagnóstico dos dados (só para você)
    },
}

PLANOS = {
    "basico":       {"fluxo", "pizza"},
    "profissional": {"fluxo", "pizza", "barras", "mensal", "top", "tabela", "filtro_avancado", "lembretes"},
    "empresarial":  {"fluxo", "pizza", "barras", "mensal", "top", "tabela", "filtro_avancado", "lembretes",
                     "resumo_hoje", "comparativo", "alertas", "tendencia", "dias_positivo", "meta"},
}
NOMES_PLANO = {"basico": "⚡ Básico", "profissional": "🚀 Profissional", "empresarial": "💎 Empresarial"}

def tem(cliente, recurso): return recurso in PLANOS.get(cliente.get("plano", "basico"), set())


# ══════════════════════════════════════════════════════════════════════════════
#  ESTILO E COMPONENTES VISUAIS
# ══════════════════════════════════════════════════════════════════════════════
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html,body,[class*="css"]{font-family:'Inter',sans-serif}
.kpi{border-radius:16px;padding:20px 22px;color:#fff;box-shadow:0 4px 20px rgba(0,0,0,.10)}
.kpi.green{background:linear-gradient(135deg,#15803d,#22c55e)}
.kpi.red{background:linear-gradient(135deg,#991b1b,#ef4444)}
.kpi.blue{background:linear-gradient(135deg,#1e40af,__COR__)}
.kpi.purple{background:linear-gradient(135deg,#4a1580,#7c3aed)}
.kpi.orange{background:linear-gradient(135deg,#92400e,#f59e0b)}
.kpi-label{font-size:11px;font-weight:700;opacity:.8;letter-spacing:1px;text-transform:uppercase}
.kpi-value{font-size:26px;font-weight:700;margin-top:6px;line-height:1.1}
.kpi-sub{font-size:12px;opacity:.75;margin-top:5px}
.banner{color:#fff;border-radius:12px;padding:14px 20px;margin:6px 0;display:flex;justify-content:space-between;align-items:center}
.banner small{font-size:11px;font-weight:700;opacity:.85;text-transform:uppercase}
.banner b{display:block;font-size:16px;margin-top:2px}
.banner span{font-size:20px;font-weight:800}
.lock{background:#f8fafc;border:2px dashed #e2e8f0;border-radius:12px;padding:18px;text-align:center;color:#475569}
.lock a{color:#16a34a;font-weight:700;text-decoration:none;margin-left:8px}
.meta-bg{background:#e2e8f0;border-radius:99px;height:18px;overflow:hidden;margin-top:10px}
.meta-fill{height:18px;border-radius:99px;display:flex;align-items:center;justify-content:flex-end;padding-right:8px;font-size:11px;font-weight:700;color:#fff}
</style>"""

def inject_css(cor="#2563eb"):
    st.markdown(CSS.replace("__COR__", cor), unsafe_allow_html=True)

def kpi(col, cor, rotulo, valor, sub=""):
    col.markdown(f'<div class="kpi {cor}"><div class="kpi-label">{rotulo}</div>'
                 f'<div class="kpi-value">{valor}</div><div class="kpi-sub">{sub}</div></div>',
                 unsafe_allow_html=True)

def banner(cor, titulo, texto, valor=""):
    st.markdown(f'<div class="banner" style="background:{cor}"><div><small>{titulo}</small>'
                f'<b>{texto}</b></div><span>{valor}</span></div>', unsafe_allow_html=True)

def bloqueio(nome, plano):
    st.markdown(f'<div class="lock">🔒 <b>{nome}</b> — disponível no plano <b>{plano}</b>'
                f'<a href="{WHATSAPP}" target="_blank">⬆️ Fazer upgrade</a></div>', unsafe_allow_html=True)

def estilo(fig, altura=280, **extra):
    fig.update_layout(height=altura, margin=dict(l=0, r=0, t=8, b=0),
                      plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", yanchor="bottom", y=1.02), **extra)
    return fig

def fmt(v): return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
def pct(v, t): return f"{v / t * 100:.1f}%" if t else "—"
def somar(d, tipo): return d.loc[d["tipo"] == tipo, "valor"].sum()


# ══════════════════════════════════════════════════════════════════════════════
#  DADOS
# ══════════════════════════════════════════════════════════════════════════════
@st.cache_data(ttl=20, show_spinner=False)
def load_data(url):
    df = pd.read_csv(url + f"&cb={int(time.time())}")
    df.columns = df.columns.str.strip()
    col_map = {}
    for c in df.columns:
        cl = c.lower()
        if   "data"  in cl:                 col_map[c] = "data"
        elif "escri" in cl or "desc" in cl: col_map[c] = "descricao"
        elif "egori" in cl:                 col_map[c] = "categoria"
        elif "tipo"  in cl:                 col_map[c] = "tipo"
        elif "alor"  in cl:                 col_map[c] = "valor"
    df = df.rename(columns=col_map)
    df["data"] = pd.to_datetime(df["data"], dayfirst=True, errors="coerce")
    df["valor"] = pd.to_numeric(
        df["valor"].astype(str).str.replace("R$", "", regex=False)
        .str.replace(".", "", regex=False).str.replace(",", ".", regex=False).str.strip(),
        errors="coerce").fillna(0)
    # aceita "Entrada", "entradas", "Saída", "saida"...
    t = df["tipo"].astype(str).str.strip().str.lower()
    df["tipo"] = np.where(t.str.startswith("entr"), "Entrada",
                  np.where(t.str.startswith("sa"), "Saída", t.str.title()))
    df = df.dropna(subset=["data"])
    df["mes"] = df["data"].dt.to_period("M").astype(str)
    df["dia"] = df["data"].dt.date
    return df

def calcular_periodo(opcao):
    hoje = datetime.today().date()
    if opcao == "Hoje":            return hoje, hoje
    if opcao == "Últimos 7 dias":  return hoje - timedelta(days=7), hoje
    if opcao == "Últimos 30 dias": return hoje - timedelta(days=30), hoje
    if opcao == "Últimos 90 dias": return hoje - timedelta(days=90), hoje
    if opcao == "Este mês":        return hoje.replace(day=1), hoje
    if opcao == "Mês anterior":
        fim = hoje.replace(day=1) - timedelta(days=1)
        return fim.replace(day=1), fim
    return datetime(2000, 1, 1).date(), hoje


# ══════════════════════════════════════════════════════════════════════════════
#  LOGIN
# ══════════════════════════════════════════════════════════════════════════════
def tela_login():
    _, col, _ = st.columns([1, 1.2, 1])
    with col:
        st.markdown("<div style='text-align:center;margin-top:60px'><div style='font-size:40px'>💰</div>"
                    "<h2 style='margin:0'>CaixaViva</h2>"
                    "<p style='color:#64748b'>Dashboard financeiro em tempo real</p></div>",
                    unsafe_allow_html=True)
        with st.form("login"):
            usuario = st.text_input("Usuário")
            senha = st.text_input("Senha", type="password")
            entrou = st.form_submit_button("Entrar →", use_container_width=True, type="primary")
        if entrou:
            u = CLIENTES.get(usuario.strip())
            if u and u["senha_hash"] == _h(senha.strip()):
                st.session_state.usuario = usuario.strip()
                st.rerun()
            st.error("Usuário ou senha incorretos.")
        st.caption("Acesso exclusivo para clientes")


# ══════════════════════════════════════════════════════════════════════════════
#  BARRA LATERAL  (só o essencial; o resto fica recolhido)
# ══════════════════════════════════════════════════════════════════════════════
def barra_lateral(cliente):
    with st.sidebar:
        st.markdown(f"### 👤 {cliente['nome']}")
        st.caption(f"Plano {NOMES_PLANO[cliente.get('plano', 'basico')]}")
        st.divider()

        if tem(cliente, "filtro_avancado"):
            opcoes = ["Hoje", "Últimos 7 dias", "Últimos 30 dias", "Últimos 90 dias",
                      "Este mês", "Mês anterior", "Todo o histórico"]
            idx = 2
        else:
            opcoes, idx = ["Últimos 7 dias", "Últimos 30 dias"], 1
        periodo = st.selectbox("📅 Período", opcoes, index=idx)
        if len(opcoes) == 2:
            st.caption("🔒 Mais períodos no plano Profissional")
        ini, fim = calcular_periodo(periodo)

        meta, alerta_pct = 0, 60
        if tem(cliente, "meta"):
            with st.expander("🎯 Meta e alertas"):
                meta = st.number_input("Faturamento alvo do mês (R$)", min_value=0, step=1000,
                                       value=int(cliente.get("meta_mensal", 0)), key="meta")
                alerta_pct = st.slider("Alertar se saídas passarem de (% das entradas)",
                                       10, 95, int(cliente.get("alerta_saidas_pct", 60)), 5, key="alerta_pct")

        st.divider()
        if st.button("↺ Atualizar dados", use_container_width=True):
            load_data.clear(); st.rerun()
        with st.expander("🔄 Atualização automática"):
            auto = st.toggle("Ativar", value=False)
            intervalo = st.slider("A cada (seg)", 10, 120, 30) if auto else 30
            st.caption("Dica: com a atualização ligada, a página volta para a primeira aba a cada ciclo.")
        if st.button("🚪 Sair", use_container_width=True):
            st.session_state.clear(); st.rerun()
        st.caption(f"🕐 Atualizado às {datetime.now().strftime('%H:%M:%S')}")
    return ini, fim, meta, alerta_pct, auto, intervalo


# ══════════════════════════════════════════════════════════════════════════════
#  GRÁFICOS
# ══════════════════════════════════════════════════════════════════════════════
def grafico_diario(d, tendencia=False):
    diario = d.groupby(["dia", "tipo"])["valor"].sum().unstack(fill_value=0).reset_index()
    fig = go.Figure()
    for tipo, cor, fill in [("Entrada", VERDE, "rgba(34,197,94,.13)"), ("Saída", VERMELHO, "rgba(239,68,68,.13)")]:
        if tipo not in diario.columns:
            continue
        fig.add_trace(go.Scatter(x=diario["dia"], y=diario[tipo], name=tipo,
                                 line=dict(color=cor, width=2.5), fill="tozeroy", fillcolor=fill,
                                 hovertemplate=f"<b>{tipo}</b><br>%{{x}}<br>R$ %{{y:,.2f}}<extra></extra>"))
        if tendencia:
            x = np.arange(len(diario))
            linha = np.poly1d(np.polyfit(x, diario[tipo].values, 1))(x)
            fig.add_trace(go.Scatter(x=diario["dia"], y=linha, name=f"Tendência de {tipo.lower()}s",
                                     line=dict(color=cor, width=1.5, dash="dot")))
    estilo(fig, 280, yaxis=dict(tickprefix="R$ ", gridcolor="#f1f5f9"), hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True)

def pizza(d, tipo, cores, col):
    dados = d[d["tipo"] == tipo].groupby("categoria")["valor"].sum().reset_index()
    if dados.empty:
        col.info(f"Sem registros de {tipo.lower()}s no período."); return
    fig = px.pie(dados, values="valor", names="categoria", hole=0.44, color_discrete_sequence=cores,
                 title=f"{'📈' if tipo == 'Entrada' else '📉'} {tipo}s por categoria")
    fig.update_traces(textposition="inside", textinfo="percent+label",
                      hovertemplate="<b>%{label}</b><br>R$ %{value:,.2f}<br>%{percent}<extra></extra>")
    fig.update_layout(height=320, margin=dict(l=0, r=0, t=36, b=0), showlegend=False,
                      paper_bgcolor="rgba(0,0,0,0)")
    col.plotly_chart(fig, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
#  ABAS
# ══════════════════════════════════════════════════════════════════════════════
def aba_visao_geral(cliente, df):
    st.subheader("Fluxo de caixa diário")
    if tem(cliente, "fluxo"): grafico_diario(df)
    else: bloqueio("Fluxo de caixa diário", "Básico")

    st.subheader("Para onde vai o dinheiro")
    if tem(cliente, "pizza"):
        c1, c2 = st.columns(2)
        pizza(df, "Entrada", px.colors.sequential.Greens_r, c1)
        pizza(df, "Saída", px.colors.sequential.Reds_r, c2)
    else:
        bloqueio("Composição por categoria", "Básico")

def aba_categorias(cliente, df):
    if not (tem(cliente, "barras") or tem(cliente, "top")):
        bloqueio("Análise por categoria", "Profissional"); return
    if tem(cliente, "barras"):
        st.subheader("Entradas vs saídas por categoria")
        comp = df.groupby(["categoria", "tipo"])["valor"].sum().reset_index()
        fig = px.bar(comp, x="categoria", y="valor", color="tipo", barmode="group", text_auto=".2s",
                     color_discrete_map={"Entrada": VERDE, "Saída": VERMELHO},
                     labels={"valor": "", "categoria": "", "tipo": ""})
        fig.update_traces(textposition="outside", hovertemplate="<b>%{x}</b><br>R$ %{y:,.2f}<extra></extra>")
        estilo(fig, 290, yaxis=dict(tickprefix="R$ ", gridcolor="#f1f5f9"))
        st.plotly_chart(fig, use_container_width=True)
    if tem(cliente, "top"):
        st.subheader("Top 6 categorias")
        c1, c2 = st.columns(2)
        for col, tipo, cor in [(c1, "Entrada", VERDE), (c2, "Saída", VERMELHO)]:
            top = (df[df["tipo"] == tipo].groupby("categoria")["valor"].sum()
                   .sort_values().tail(6).reset_index())
            if top.empty:
                col.info(f"Sem dados de {tipo.lower()}s."); continue
            fig = px.bar(top, x="valor", y="categoria", orientation="h", color_discrete_sequence=[cor],
                         labels={"valor": "", "categoria": ""}, title=f"{tipo}s")
            fig.update_traces(text=[fmt(v) for v in top["valor"]], textposition="outside")
            fig.update_layout(height=250, margin=dict(l=0, r=80, t=36, b=0), showlegend=False,
                              plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                              xaxis=dict(tickprefix="R$ ", gridcolor="#f1f5f9"))
            col.plotly_chart(fig, use_container_width=True)

def aba_mensal(cliente, df_all):
    st.subheader("Resumo mensal e saldo")
    if not tem(cliente, "mensal"):
        bloqueio("Resumo mensal", "Profissional"); return
    st.caption("Considera todo o histórico da planilha, independente do período escolhido.")
    piv = df_all.groupby(["mes", "tipo"])["valor"].sum().unstack(fill_value=0).reset_index().sort_values("mes")
    piv["Saldo"] = piv.get("Entrada", 0) - piv.get("Saída", 0)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    for tipo, cor in [("Entrada", VERDE), ("Saída", VERMELHO)]:
        if tipo in piv.columns:
            fig.add_trace(go.Bar(x=piv["mes"], y=piv[tipo], name=tipo, marker_color=cor, opacity=.85),
                          secondary_y=False)
    fig.add_trace(go.Scatter(x=piv["mes"], y=piv["Saldo"], name="Saldo", mode="lines+markers+text",
                             line=dict(color=cliente["cor"], width=3, dash="dot"),
                             text=[fmt(v) for v in piv["Saldo"]], textposition="top center",
                             textfont=dict(size=10, color=cliente["cor"])), secondary_y=True)
    estilo(fig, 320, barmode="group")
    fig.update_yaxes(tickprefix="R$ ", gridcolor="#f1f5f9", secondary_y=False)
    fig.update_yaxes(tickprefix="R$ ", showgrid=False, secondary_y=True)
    st.plotly_chart(fig, use_container_width=True)

def aba_painel_mes(cliente, df_all, meta, alerta_pct):
    if not tem(cliente, "resumo_hoje"):
        bloqueio("Painel do mês (hoje, comparativo, meta, projeção)", "Empresarial"); return

    hoje = datetime.today().date()
    ini_mes = hoje.replace(day=1)
    fim_ant = ini_mes - timedelta(days=1)
    ini_ant = fim_ant.replace(day=1)
    entre = lambda a, b: df_all[(df_all["dia"] >= a) & (df_all["dia"] <= b)]
    d_hoje, d_mes, d_ant = entre(hoje, hoje), entre(ini_mes, hoje), entre(ini_ant, fim_ant)
    ent_m, sai_m = somar(d_mes, "Entrada"), somar(d_mes, "Saída")
    ent_a, sai_a = somar(d_ant, "Entrada"), somar(d_ant, "Saída")

    # Hoje
    st.subheader("Hoje")
    ent_h, sai_h = somar(d_hoje, "Entrada"), somar(d_hoje, "Saída")
    c1, c2, c3 = st.columns(3)
    kpi(c1, "green", "📈 Entradas hoje", fmt(ent_h), f"{(d_hoje['tipo'] == 'Entrada').sum()} lançamentos")
    kpi(c2, "red", "📉 Saídas hoje", fmt(sai_h), f"{(d_hoje['tipo'] == 'Saída').sum()} lançamentos")
    kpi(c3, "blue" if ent_h >= sai_h else "red", "💼 Saldo hoje", fmt(ent_h - sai_h),
        "✅ Dia positivo" if ent_h >= sai_h else "⚠️ Dia negativo")

    # Alerta de saídas
    if tem(cliente, "alertas") and ent_m > 0 and sai_m / ent_m * 100 >= alerta_pct:
        banner("linear-gradient(135deg,#7f1d1d,#ef4444)", "⚠️ Alerta de saídas",
               f"As saídas do mês já são {sai_m / ent_m * 100:.1f}% das entradas (limite: {alerta_pct}%).")

    # Comparativo
    if tem(cliente, "comparativo"):
        st.subheader("Este mês vs mês anterior")
        var = lambda a, b: (a - b) / b * 100 if b else 0
        v_e, v_s = var(ent_m, ent_a), var(sai_m, sai_a)
        c1, c2 = st.columns(2)
        kpi(c1, "green" if v_e >= 0 else "red", "Entradas", fmt(ent_m), f"{v_e:+.1f}% | anterior: {fmt(ent_a)}")
        kpi(c2, "red" if v_s >= 0 else "green", "Saídas", fmt(sai_m), f"{v_s:+.1f}% | anterior: {fmt(sai_a)}")

    # Meta
    if tem(cliente, "meta") and meta > 0:
        st.subheader("Meta de faturamento do mês")
        prog = min(ent_m / meta * 100, 100)
        cor = VERDE if prog >= 100 else "#f59e0b" if prog >= 60 else VERMELHO
        msg = "✅ Meta atingida!" if prog >= 100 else f"Faltam {fmt(max(meta - ent_m, 0))} para a meta"
        st.markdown(f"**{fmt(ent_m)}** de {fmt(meta)}"
                    f'<div class="meta-bg"><div class="meta-fill" style="width:{prog:.1f}%;background:{cor}">'
                    f"{prog:.0f}%</div></div>", unsafe_allow_html=True)
        st.caption(msg)

    # Projeção
    if tem(cliente, "dias_positivo"):
        st.subheader("Projeção para o fim do mês (estimativa pela média diária)")
        passados = (hoje - ini_mes).days + 1
        total = calendar.monthrange(hoje.year, hoje.month)[1]
        media_e, media_s = ent_m / passados, sai_m / passados
        proj_e, proj_saldo = media_e * total, (media_e - media_s) * total
        c1, c2, c3 = st.columns(3)
        kpi(c1, "orange", "📆 Dias restantes", total - passados, f"de {total} dias no mês")
        kpi(c2, "purple", "📈 Entradas previstas", fmt(proj_e), f"média {fmt(media_e)}/dia")
        kpi(c3, "blue" if proj_saldo >= 0 else "red", "💼 Saldo previsto", fmt(proj_saldo),
            "✅ Mês positivo" if proj_saldo >= 0 else "⚠️ Risco de fechar negativo")

    # Tendência
    if tem(cliente, "tendencia"):
        st.subheader("Tendência do mês")
        if d_mes["dia"].nunique() >= 3: grafico_diario(d_mes, tendencia=True)
        else: st.info("Precisa de pelo menos 3 dias com lançamentos no mês para mostrar a tendência.")

def aba_lancamentos(cliente, df):
    if not tem(cliente, "tabela"):
        bloqueio("Tabela de lançamentos", "Profissional"); return
    c1, c2 = st.columns([1, 2])
    tipo = c1.radio("Tipo", ["Todos", "Entrada", "Saída"], horizontal=True)
    busca = c2.text_input("Buscar", placeholder="descrição ou categoria")
    t = df if tipo == "Todos" else df[df["tipo"] == tipo]
    if busca:
        mask = pd.Series(False, index=t.index)
        for c in ("descricao", "categoria"):
            if c in t.columns:
                mask |= t[c].astype(str).str.contains(busca, case=False, na=False)
        t = t[mask]
    cols = [c for c in ["data", "descricao", "categoria", "tipo", "valor"] if c in t.columns]
    t = t[cols].sort_values("data", ascending=False)
    total = len(t)
    if not st.checkbox(f"Mostrar todos os {total} registros (padrão: 15 mais recentes)"):
        t = t.head(15)
    t = t.copy()
    t["data"] = t["data"].dt.strftime("%d/%m/%Y")
    t["tipo"] = t["tipo"].map(lambda x: "✅ Entrada" if x == "Entrada" else "🔴 Saída")
    if "valor" in t.columns: t["valor"] = t["valor"].map(fmt)
    st.dataframe(t.reset_index(drop=True), use_container_width=True, height=380)

def pagamentos_proximos():
    hoje = datetime.today().date()
    return [p for p in st.session_state.get("pagamentos", []) if 0 <= (p["vencimento"] - hoje).days <= 3]

def aba_lembretes(cliente):
    if not tem(cliente, "lembretes"):
        bloqueio("Lembretes de pagamentos", "Profissional"); return
    hoje = datetime.today().date()
    pags = st.session_state.setdefault("pagamentos", [])
    st.caption("⚠️ Os lembretes ficam guardados só nesta sessão: ao sair ou recarregar a página eles somem.")

    with st.expander("➕ Cadastrar novo pagamento futuro"):
        with st.form("novo_pagamento", clear_on_submit=True):
            a, b, c = st.columns(3)
            desc = a.text_input("Descrição", placeholder="Ex: Aluguel, Fornecedor...")
            valor = b.number_input("Valor (R$)", min_value=0.0, step=50.0, format="%.2f")
            venc = c.date_input("Vencimento", min_value=hoje)
            if st.form_submit_button("💾 Salvar lembrete", use_container_width=True, type="primary"):
                if desc and valor > 0:
                    pags.append({"descricao": desc, "valor": valor, "vencimento": venc}); st.rerun()
                else:
                    st.warning("Preencha a descrição e o valor.")

    if not pags:
        st.info("Nenhum pagamento cadastrado."); return
    for p in sorted(pags, key=lambda x: x["vencimento"]):
        dias = (p["vencimento"] - hoje).days
        status = ("Vencido" if dias < 0 else "🔴 Vence hoje" if dias == 0
                  else f"⚠️ {dias}d" if dias <= 3 else f"🟢 {dias}d")
        c1, c2, c3, c4, c5 = st.columns([3, 2, 2, 2, 1])
        c1.write(f"**{p['descricao']}**")
        c2.write(p["vencimento"].strftime("%d/%m/%Y"))
        c3.write(fmt(p["valor"]))
        c4.write(status)
        if c5.button("🗑️", key=f"del_{id(p)}", help="Remover"):
            pags.remove(p); st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
#  PÁGINA PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════
def dashboard(cliente, df_all, ini, fim, meta, alerta_pct):
    st.title("📊 Dashboard de Caixa")
    st.caption(f"{cliente['nome']}  •  {ini.strftime('%d/%m/%Y')} → {fim.strftime('%d/%m/%Y')}")

    if cliente.get("admin"):
        with st.expander("🔍 Diagnóstico dos dados (admin)"):
            st.write(f"Linhas: `{len(df_all)}` | Colunas: `{list(df_all.columns)}`")
            st.write(f"Valores em Tipo: `{df_all['tipo'].unique().tolist()}`")
            st.dataframe(df_all.head(5))

    df = df_all[(df_all["dia"] >= ini) & (df_all["dia"] <= fim)].copy()
    if df.empty:
        st.warning("Nenhum registro no período. Adicione dados na planilha ou escolha outro período.")
        return

    # Lembretes de pagamento próximos: aparecem no topo, onde não passam despercebidos
    if tem(cliente, "lembretes"):
        for p in pagamentos_proximos():
            dias = (p["vencimento"] - datetime.today().date()).days
            titulo, cor = (("⚠️ Vence hoje", "#991b1b") if dias == 0 else
                           ("⚠️ Vence amanhã", "#92400e") if dias == 1 else
                           (f"🔔 Vence em {dias} dias", "#1e40af"))
            banner(cor, titulo, p["descricao"], fmt(p["valor"]))

    # Resumo em uma frase + 4 números principais
    ent, sai = somar(df, "Entrada"), somar(df, "Saída")
    saldo = ent - sai
    st.markdown(f"No período você **recebeu {fmt(ent)}** e **gastou {fmt(sai)}**: "
                f"{'sobraram' if saldo >= 0 else 'faltaram'} **{fmt(abs(saldo))}**.")
    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "green", "📈 Entradas", fmt(ent), f"{(df['tipo'] == 'Entrada').sum()} lançamentos")
    kpi(c2, "red", "📉 Saídas", fmt(sai), f"{(df['tipo'] == 'Saída').sum()} lançamentos")
    kpi(c3, "blue" if saldo >= 0 else "red", "💼 Saldo (entradas − saídas)", fmt(saldo),
        "✅ Positivo" if saldo >= 0 else "⚠️ Negativo")
    kpi(c4, "orange", "🧮 Gasto sobre entradas", pct(sai, ent), "quanto do que entrou já saiu")
    st.write("")

    abas = st.tabs(["📊 Visão geral", "🗂️ Categorias", "📆 Mensal", "💎 Painel do mês",
                    "🧾 Lançamentos", "🔔 Lembretes"])
    with abas[0]: aba_visao_geral(cliente, df)
    with abas[1]: aba_categorias(cliente, df)
    with abas[2]: aba_mensal(cliente, df_all)
    with abas[3]: aba_painel_mes(cliente, df_all, meta, alerta_pct)
    with abas[4]: aba_lancamentos(cliente, df)
    with abas[5]: aba_lembretes(cliente)


inject_css()
if not st.session_state.get("usuario"):
    tela_login()
    st.stop()

cliente = CLIENTES[st.session_state.usuario]
inject_css(cliente["cor"])
ini, fim, meta, alerta_pct, auto, intervalo = barra_lateral(cliente)

try:
    df_all = load_data(cliente["sheet_url"])
except Exception as e:
    st.error("Erro ao carregar a planilha. Verifique se ela está com acesso público.")
    st.code(str(e)); st.stop()

dashboard(cliente, df_all, ini, fim, meta, alerta_pct)

if auto:
    time.sleep(intervalo)
    st.rerun()
