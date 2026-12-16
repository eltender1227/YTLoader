// Común al botón, al clic derecho y a los atajos: manda el enlace a YTLoader con «ytloader://agregar?…».
// YTLoader solo lo AÑADE a la lista (no empieza a descargar): la descarga la decides tú en YTLoader.

export function esEnlaceValido(url) {
  return typeof url === "string" && /^https?:\/\//i.test(url) && url.length <= 2040;
}

export function limpiarTitulo(titulo) {
  return (titulo || "")
    .replace(/^\(\d+\)\s*/, "")              // «(3) Canción…»: avisos sin leer de YouTube
    .replace(/\s*[-–|]\s*YouTube( Music)?$/i, "")
    .trim()
    .slice(0, 120);
}

export async function enviarAYTLoader(tabId, url, tipo, titulo) {
  if (!esEnlaceValido(url)) {
    return false;
  }
  const destino = "ytloader://agregar?" + new URLSearchParams({
    url,
    tipo: tipo === "musica" ? "musica" : "video",
    titulo: limpiarTitulo(titulo),
  }).toString();
  // Abrir un enlace ytloader:// no cambia de página: el navegador se lo pasa a YTLoader
  // (la primera vez pregunta si abrir YTLoader; marca «Permitir siempre»).
  await chrome.tabs.update(tabId, { url: destino });
  return true;
}
