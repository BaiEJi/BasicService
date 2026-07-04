/**
 * 复制文本到剪贴板。
 *
 * 优先使用 Clipboard API（需 HTTPS 或 localhost），
 * 否则 fallback 到 execCommand('copy')（兼容 HTTP 环境）。
 */
export async function copyToClipboard(text: string): Promise<boolean> {
  // 尝试 Clipboard API
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // fall through to fallback
    }
  }

  // Fallback：创建临时 textarea + execCommand
  try {
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    textarea.style.pointerEvents = 'none';
    document.body.appendChild(textarea);
    textarea.focus();
    textarea.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(textarea);
    return ok;
  } catch {
    return false;
  }
}
