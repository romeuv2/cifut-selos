/*
  Página "Selos": lista completa com filtros.
  Lê dados/selos.json e filtra no próprio navegador (rápido mesmo com milhares de linhas).
  Os filtros ficam no endereço (?selo=ouro&time=vasco...), então dá para compartilhar o link filtrado.
*/
{
  const raiz = document.body.dataset.raiz || "";
  const $ = id => document.getElementById(id);
  const form = $("filtros"), lista = $("lista"), info = $("info"), mais = $("mais");
  const NOMES = { diamante: "Diamante", ouro: "Ouro", prata: "Prata", bronze: "Bronze", cifut: "Selo CifutBR", sem: "Sem selo", indefinido: "Indefinido" };
  const POR_PAGINA = 60;
  let todos = [], visiveis = POR_PAGINA;

  const norm = s => String(s).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "");
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // ---- estado dos filtros <-> endereço ----
  function leEndereco() {
    const p = new URLSearchParams(location.search);
    form.q.value = p.get("q") || "";
    form.time.value = p.get("time") || "";
    form.ano.value = p.get("ano") || "";
    form.janela.value = p.get("janela") || "";
    form.ordem.value = p.get("ordem") || "recentes";
    const selos = (p.get("selo") || "").split(",").filter(Boolean);
    for (const b of form.querySelectorAll("[data-selo]")) b.setAttribute("aria-pressed", selos.includes(b.dataset.selo));
  }
  function filtros() {
    return {
      q: form.q.value.trim(), time: form.time.value, ano: form.ano.value, janela: form.janela.value,
      ordem: form.ordem.value,
      selos: [...form.querySelectorAll("[data-selo][aria-pressed=true]")].map(b => b.dataset.selo),
    };
  }
  function gravaEndereco(f) {
    const p = new URLSearchParams();
    if (f.q) p.set("q", f.q);
    if (f.selos.length) p.set("selo", f.selos.join(","));
    if (f.time) p.set("time", f.time);
    if (f.ano) p.set("ano", f.ano);
    if (f.janela) p.set("janela", f.janela);
    if (f.ordem !== "recentes") p.set("ordem", f.ordem);
    const qs = p.toString();
    history.replaceState(null, "", location.pathname + (qs ? "?" + qs : ""));
  }

  // ---- desenho de um post (igual ao das outras páginas) ----
  function clube(nome, slug) { return `<a href="${raiz}clube/${esc(slug)}/">${esc(nome)}</a>`; }
  function post(p) {
    const origens = p.origem.split("/").map((n, i) => clube(n, p.origem_slugs[i])).join("/");
    return `<li class="post">
      <svg class="m" role="img" aria-label="${NOMES[p.selo]}"><use href="#m-${esc(p.selo)}"/></svg>
      <div>
        <a class="quem" href="${raiz}jogador/${esc(p.jogador_slug)}/">${esc(p.jogador)}</a>
        <div class="rota"><span class="de">${origens}</span><span class="seta" aria-label="para">→</span>${clube(p.destino, p.destino_slug)}</div>
        <div class="meta"><span class="tag s-${esc(p.selo)}">${NOMES[p.selo] || ""}</span><span>${p.janela}ª janela de ${p.ano}</span>${p.data ? `<time datetime="${p.data.replace(" ", "T")}">postado em ${p.data.slice(8, 10)}/${p.data.slice(5, 7)}/${p.data.slice(0, 4)}</time>` : ""}</div>
      </div>
      ${p.post ? `<a class="btn" href="${esc(p.post)}" target="_blank" rel="noopener">Ver post ↗</a>` : ""}
    </li>`;
  }

  function desenha(manterQuantidade) {
    const f = filtros();
    gravaEndereco(f);
    if (!manterQuantidade) visiveis = POR_PAGINA;
    const q = norm(f.q);
    let res = todos.filter(p =>
      (!q || p._nome.includes(q)) &&
      (!f.selos.length || f.selos.includes(p.selo)) &&
      (!f.time || p.destino_slug === f.time || p.origem_slugs.includes(f.time)) &&
      (!f.ano || String(p.ano) === f.ano) &&
      (!f.janela || String(p.janela) === f.janela));
    if (f.ordem === "recentes") res = res.slice().reverse();

    const n = res.length;
    info.textContent = n ? `${n} ${n === 1 ? "selo encontrado" : "selos encontrados"}` : "";
    $("limpar").hidden = !(f.q || f.selos.length || f.time || f.ano || f.janela);
    if (!n) {
      lista.innerHTML = `<p class="vazio">Nenhum selo com esses filtros. <button type="button" class="btn" id="limpar2">Limpar filtros</button></p>`;
      $("limpar2").onclick = limpa;
      mais.hidden = true;
      return;
    }
    // agrupa por ano + janela
    const parte = res.slice(0, visiveis);
    let html = "", grupo = null;
    for (const p of parte) {
      const k = p.ano + "-" + p.janela;
      if (k !== grupo) {
        if (grupo) html += "</ul></div>";
        html += `<div class="janela"><h3><a href="${raiz}janela/${p.ano}-${p.janela}/"><b>${p.ano}</b> ${p.janela}ª janela</a></h3><ul class="posts">`;
        grupo = k;
      }
      html += post(p);
    }
    lista.innerHTML = `<div class="tempo">${html}</ul></div></div>`;
    mais.hidden = n <= visiveis;
    mais.textContent = `Mostrar mais (${Math.min(POR_PAGINA, n - visiveis)} de ${n - visiveis} restantes)`;
  }

  function limpa() {
    form.reset();
    for (const b of form.querySelectorAll("[data-selo]")) b.setAttribute("aria-pressed", "false");
    desenha();
  }

  form.addEventListener("input", () => desenha());
  form.addEventListener("submit", e => e.preventDefault());
  form.addEventListener("click", e => {
    const b = e.target.closest("[data-selo]");
    if (!b) return;
    b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") !== "true");
    desenha();
  });
  $("limpar").addEventListener("click", limpa);
  mais.addEventListener("click", () => { visiveis += POR_PAGINA; desenha(true); });

  leEndereco();
  fetch(raiz + "dados/selos.json")
    .then(r => r.json())
    .then(d => {
      todos = d.selos.map(p => Object.assign(p, { _nome: norm(p.jogador) }));
      desenha();
    })
    .catch(() => { lista.innerHTML = `<p class="vazio">Não consegui carregar os selos. Tente recarregar a página.</p>`; });
}
