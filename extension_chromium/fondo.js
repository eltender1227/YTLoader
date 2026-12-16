// Clic derecho («Enviar a YTLoader») y atajos de teclado (Alt+Shift+M / Alt+Shift+V).
import { enviarAYTLoader, esEnlaceValido } from "./enviar.js";

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    const contextos = ["page", "link", "video", "audio"];
    chrome.contextMenus.create({ id: "ytloader", title: "Enviar a YTLoader", contexts: contextos });
    chrome.contextMenus.create({ id: "musica", parentId: "ytloader", title: "♪  Como música", contexts: contextos });
    chrome.contextMenus.create({ id: "video", parentId: "ytloader", title: "▶  Como video", contexts: contextos });
  });
});

function enlaceDelClic(info, tab) {
  if (esEnlaceValido(info.linkUrl)) {
    return { url: info.linkUrl, titulo: info.selectionText || "" };   // clic derecho sobre un enlace
  }
  // Un <video>/<audio> con su propio archivo (no los «blob:» de YouTube, que no sirven fuera de la página)
  if ((info.mediaType === "video" || info.mediaType === "audio") && esEnlaceValido(info.srcUrl)) {
    return { url: info.srcUrl, titulo: tab?.title || "" };
  }
  return { url: info.pageUrl || tab?.url, titulo: tab?.title || "" };
}

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (!tab?.id || (info.menuItemId !== "musica" && info.menuItemId !== "video")) {
    return;
  }
  const { url, titulo } = enlaceDelClic(info, tab);
  enviarAYTLoader(tab.id, url, info.menuItemId, titulo);
});

chrome.commands.onCommand.addListener(async (comando, tab) => {
  const pestaña = tab || (await chrome.tabs.query({ active: true, currentWindow: true }))[0];
  if (!pestaña?.id) {
    return;
  }
  enviarAYTLoader(pestaña.id, pestaña.url, comando === "enviar-musica" ? "musica" : "video", pestaña.title);
});
