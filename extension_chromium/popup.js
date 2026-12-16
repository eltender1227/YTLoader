import { enviarAYTLoader, esEnlaceValido, limpiarTitulo } from "./enviar.js";

const [pestaña] = await chrome.tabs.query({ active: true, currentWindow: true });
const titulo = document.getElementById("titulo");
const url = document.getElementById("url");
const estado = document.getElementById("estado");
const botones = [document.getElementById("musica"), document.getElementById("video")];

const valido = pestaña && esEnlaceValido(pestaña.url);
titulo.textContent = valido ? (limpiarTitulo(pestaña.title) || "Esta página") : "Aquí no hay nada que descargar";
url.textContent = valido ? new URL(pestaña.url).hostname.replace(/^www\./, "") : "Abre un video o una canción (YouTube, TikTok…)";

for (const boton of botones) {
  boton.disabled = !valido;
  boton.addEventListener("click", async () => {
    botones.forEach((b) => (b.disabled = true));
    const tipo = boton.id === "musica" ? "musica" : "video";
    try {
      await enviarAYTLoader(pestaña.id, pestaña.url, tipo, pestaña.title);
      estado.textContent = tipo === "musica" ? "♪ Enviado a la lista de Música" : "▶ Enviado a la lista de Video";
      estado.className = "estado ok";
      estado.hidden = false;
      setTimeout(() => window.close(), 1400);
    } catch (error) {
      estado.textContent = "No se pudo abrir YTLoader. ¿Está instalado?";
      estado.className = "estado error";
      estado.hidden = false;
      botones.forEach((b) => (b.disabled = false));
    }
  });
}
