/*
  Busca com sugestões.
  Lê dados/busca.json (lista de jogadores e clubes) e mostra sugestões enquanto a pessoa digita.
  Ignora acento, maiúscula e espaço: "sergio" acha "Sérgio Oliveira"; "vitorroque" acha "Vitor Roque".
*/
{
  const form = document.getElementById("busca");
  const input = document.getElementById("q");
  const lista = document.getElementById("sugestoes");
  const aviso = document.getElementById("busca-aviso");
  const raiz = form.dataset.raiz || "";
  const NOMES = { diamante: "Diamante", ouro: "Ouro", prata: "Prata", bronze: "Bronze", cifut: "Selo CifutBR", sem: "Sem selo", indefinido: "Indefinido" };

  let itens = [];      // [{tipo, nome, slug, n, selo, extra, chave, palavras}]
  let mostrados = [];  // sugestões na tela agora
  let ativo = -1;      // qual sugestão está destacada (setas do teclado)

  const norm = s => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim();
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  fetch(raiz + "dados/busca.json")
    .then(r => r.json())
    .then(d => {
      const prepara = (tipo) => ([nome, slug, n, selo, extra]) => {
        const k = norm(nome);
        return { tipo, nome, slug, n, selo, extra, chave: k, junto: k.replace(/ /g, ""), palavras: k.split(" ") };
      };
      itens = d.jogadores.map(prepara("jogador")).concat(d.clubes.map(prepara("clube")));
      if (input.value) mostra();
    })
    .catch(() => { aviso.textContent = "Não consegui carregar a busca. Tente recarregar a página."; });

  // Nota de cada item para a busca (menor = melhor). null = não combina.
  function nota(item, q, qJunto) {
    if (item.chave.startsWith(q)) return 0;
    if (item.palavras.some(p => p.startsWith(q))) return 1;
    if (item.chave.includes(q)) return 2;
    if (qJunto.length > 2 && item.junto.includes(qJunto)) return 3;
    return null;
  }

  function procura(texto) {
    const q = norm(texto);
    if (!q) return [];
    const qJunto = q.replace(/ /g, "");
    const achados = [];
    for (const it of itens) {
      const n = nota(it, q, qJunto);
      if (n !== null) achados.push([n, it]);
    }
    achados.sort((a, b) => a[0] - b[0] || b[1].n - a[1].n || a[1].nome.localeCompare(b[1].nome, "pt"));
    const jog = achados.filter(a => a[1].tipo === "jogador").slice(0, 8).map(a => a[1]);
    const clu = achados.filter(a => a[1].tipo === "clube").slice(0, 3).map(a => a[1]);
    return jog.concat(clu);
  }

  function link(it) { return raiz + it.tipo + "/" + it.slug + "/"; }

  function mostra() {
    mostrados = procura(input.value);
    ativo = mostrados.length ? 0 : -1;
    if (!input.value.trim()) { fecha(); aviso.textContent = ""; return; }
    if (!mostrados.length) {
      fecha();
      aviso.textContent = itens.length ? `Nenhum jogador ou clube encontrado para “${input.value.trim()}”.` : "";
      return;
    }
    aviso.textContent = "";
    let tipoAnterior = "";
    lista.innerHTML = mostrados.map((it, i) => {
      const titulo = it.tipo !== tipoAnterior ? `<li class="sug-grupo" role="presentation">${it.tipo === "jogador" ? "Jogadores" : "Clubes"}</li>` : "";
      tipoAnterior = it.tipo;
      const posts = `${it.n} ${it.n === 1 ? "selo" : "selos"}`;
      const detalhe = it.tipo === "jogador" ? `${posts} · último: ${esc(it.extra)}` : posts;
      return `${titulo}<li role="option" id="sug-${i}" aria-selected="${i === ativo}">
        <a href="${link(it)}" tabindex="-1">
          <svg class="m" aria-hidden="true"><use href="#m-${esc(it.selo)}"/></svg>
          <span><b>${esc(it.nome)}</b><small>${detalhe}</small></span>
          <span class="tag s-${esc(it.selo)}">${NOMES[it.selo] || ""}</span>
        </a></li>`;
    }).join("");
    lista.hidden = false;
    input.setAttribute("aria-expanded", "true");
    marca();
  }

  function marca() {
    lista.querySelectorAll("[role=option]").forEach((li, i) => li.setAttribute("aria-selected", i === ativo));
    input.setAttribute("aria-activedescendant", ativo >= 0 ? "sug-" + ativo : "");
    const el = document.getElementById("sug-" + ativo);
    if (el) el.scrollIntoView({ block: "nearest" });
  }

  function fecha() {
    lista.hidden = true;
    lista.innerHTML = "";
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  }

  input.addEventListener("input", mostra);
  input.addEventListener("focus", () => { if (input.value.trim()) mostra(); });
  input.addEventListener("keydown", e => {
    if (lista.hidden) return;
    if (e.key === "ArrowDown") { e.preventDefault(); ativo = (ativo + 1) % mostrados.length; marca(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); ativo = (ativo - 1 + mostrados.length) % mostrados.length; marca(); }
    else if (e.key === "Escape") { fecha(); }
  });
  form.addEventListener("submit", e => {
    e.preventDefault();
    const res = mostrados.length ? mostrados : procura(input.value);
    const escolhido = res[Math.max(ativo, 0)];
    if (escolhido) location.href = link(escolhido);
  });
  document.addEventListener("click", e => { if (!form.contains(e.target)) fecha(); });

  // atalho: apertar "/" em qualquer lugar da página vai direto para a busca
  document.addEventListener("keydown", e => {
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) return;
    const alvo = e.target;
    if (alvo.closest && alvo.closest("input, textarea, select, [contenteditable]")) return;
    e.preventDefault();
    input.focus();
    input.scrollIntoView({ block: "center", behavior: "smooth" });
  });
}
