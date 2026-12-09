
import { api } from "../api/client";

export async function openMemoryBook({
  albumId,
  title,
  storyTitle = "",
  english = "",
  tamil = ""
}) {

  const preview = window.open("", "_blank");

  if (!preview) {
    throw new Error(
      "Allow pop-ups to open the memory book."
    );
  }

  const doc = preview.document;
  doc.title = title || "Memory Book";

  doc.body.replaceChildren();

  const css = doc.createElement("style");

  css.textContent = `
    @page {
      size: A4;
      margin: 18mm;
    }

    * {
      box-sizing: border-box;
    }

    body {
      font-family: "Nirmala UI", "Latha",
        "Noto Sans Tamil", Arial, sans-serif;
      color: #203344;
      max-width: 850px;
      margin: 30px auto;
      padding: 20px;
      line-height: 1.8;
      overflow-wrap: anywhere;
    }

    h1 {
      font-size: 32px;
      color: #204b63;
    }

    h2 {
      color: #204b63;
      border-bottom: 1px solid #cbd5e1;
      padding-bottom: 8px;
    }

    .cover {
      min-height: 240px;
      padding: 36px;
      background: #edf5f7;
      border-radius: 14px;
      margin-bottom: 30px;
    }

    .story {
      white-space: pre-wrap;
      font-size: 13pt;
      line-height: 1.9;
    }

    .memory {
      break-inside: avoid;
      margin: 24px 0;
      padding: 16px;
      border: 1px solid #d8e0e5;
      border-radius: 10px;
    }

    .memory img {
      width: 100%;
      max-height: 360px;
      object-fit: contain;
      border-radius: 8px;
    }

    .caption {
      white-space: pre-wrap;
    }

    .meta {
      font-size: 10pt;
      color: #64748b;
    }

    button {
      background: #204b63;
      color: white;
      padding: 12px 24px;
      border: none;
      border-radius: 8px;
      cursor: pointer;
      font-size: 15px;
    }

    @media print {
      .no-print {
        display: none !important;
      }

      body {
        margin: 0;
        padding: 0;
      }

      .cover {
        break-after: page;
      }

      .story-section {
        break-before: page;
      }

      .gallery {
        break-before: page;
      }
    }
  `;

  doc.head.appendChild(css);

  function add(parent, tag, text, className) {

    const element = doc.createElement(tag);

    if (text !== undefined) {
      element.textContent = text;
    }

    if (className) {
      element.className = className;
    }

    parent.appendChild(element);

    return element;
  }

  const status = add(
    doc.body,
    "p",
    "Preparing your memory book...",
    "no-print"
  );

  const urls = [];

  preview.addEventListener("pagehide", () => {
    urls.forEach(url => URL.revokeObjectURL(url));
  });

  try {

    const { data } = await api.get(
      `/api/albums/${albumId}`
    );

    if (preview.closed) return;

    const media = Array.isArray(data.media)
      ? data.media
      : [];

    const cover = add(
      doc.body,
      "section",
      undefined,
      "cover"
    );

    add(cover, "p", "MEMORYLENS AI");
    add(cover, "h1", title || "Memory Book");

    add(
      cover,
      "h2",
      storyTitle || "Personal Photo Book"
    );

    add(cover, "p", `${media.length} memories`);

    add(
      cover,
      "p",
      "AI-assisted descriptions and narrative. " +
      "Review details before sharing."
    );

    if (english.trim()) {

      const section = add(
        doc.body,
        "section",
        undefined,
        "story-section"
      );

      add(section, "h2", "English Memory Story");

      add(section, "div", english, "story");
    }

    if (tamil.trim()) {

      const section = add(
        doc.body,
        "section",
        undefined,
        "story-section"
      );

      section.lang = "ta";

      add(
        section,
        "h2",
        "\u0ba4\u0bae\u0bbf\u0bb4\u0bcd " +
        "\u0b95\u0ba4\u0bc8"
      );

      add(section, "div", tamil, "story");
    }

    const gallery = add(
      doc.body,
      "section",
      undefined,
      "gallery"
    );

    add(gallery, "h2", "Memory Gallery");

    for (const item of media) {

      if (preview.closed) return;

      const card = add(
        gallery,
        "article",
        undefined,
        "memory"
      );

      if (item.media_type === "image") {

        try {

          const response = await api.get(
            `/api/media/${item.id}/preview`,
            { responseType: "blob" }
          );

          if (preview.closed) return;

          const url = URL.createObjectURL(
            response.data
          );

          urls.push(url);

          const image = add(card, "img");

          image.alt = item.filename || "Memory";
          image.src = url;

          await image.decode();

        } catch {

          const image = card.querySelector("img");

          if (image) image.remove();

          add(card, "p", "Image preview unavailable");
        }
      }

      add(card, "h3", item.filename || "Memory");

      const date = item.original_timestamp;

      add(
        card,
        "p",
        date
          ? `Recorded date: ${date}`
          : "Date unavailable",
        "meta"
      );

      add(
        card,
        "div",
        item.caption || "Description unavailable",
        "caption"
      );

    }

    if (doc.fonts) {
      await doc.fonts.ready;
    }

    status.remove();

    const toolbar = doc.createElement("div");

    toolbar.className = "no-print";
    toolbar.style.marginBottom = "20px";

    const button = add(
      toolbar,
      "button",
      "Print / Save as PDF"
    );

    button.onclick = () => preview.print();

    doc.body.prepend(toolbar);

  } catch (exc) {

    status.textContent = "Memory book creation failed.";

    throw exc;

  }
}
