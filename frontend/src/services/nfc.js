/** Web NFC when available. Tags carry only a pseudonymous token. */

export async function scanTag() {
  if ("NDEFReader" in window) {
    const reader = new NDEFReader();
    await reader.scan();
    return new Promise((resolve, reject) => {
      const t = setTimeout(() => reject(new Error("NFC scan timed out")), 20000);
      reader.onreading = (event) => {
        clearTimeout(t);
        const decoder = new TextDecoder();
        for (const rec of event.message.records) {
          const text = decoder.decode(rec.data);
          const token = text.trim();
          if (token) resolve(token);
        }
      };
      reader.onreadingerror = () => {
        clearTimeout(t);
        reject(new Error("NFC read failed"));
      };
    });
  }
  throw new Error("WEB_NFC_UNAVAILABLE");
}

export function nfcHint() {
  return "NFC tags store only a token such as SAHAI-M-DEMOC — never BP, diagnosis, or history.";
}
