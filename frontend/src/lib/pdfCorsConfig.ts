/**
 * PDF CORS Configuration
 *
 * 已知不支持CORS的学术PDF源站列表。
 * 这些域名的PDF应直接使用代理端点加载，跳过无谓的CORS检测。
 */

// 已知CORS受限的学术PDF源站域名
export const CORS_BLOCKED_DOMAINS = [
  // 预印本平台
  'arxiv.org',
  'export.arxiv.org',
  'biorxiv.org',
  'medrxiv.org',

  // 学术出版商
  'ieee.org',
  'ieeexplore.ieee.org',
  'dl.acm.org',
  'acm.org',
  'link.springer.com',
  'springer.com',
  'sciencedirect.com',
  'elsevier.com',
  'nature.com',
  'science.org',
  'aaas.org',
  'pnas.org',
  'wiley.com',
  'onlinelibrary.wiley.com',
  'tandfonline.com',
  'mdpi.com',
  'frontiersin.org',
  'oup.com',  // Oxford University Press
  'academic.oup.com',
  'cambridge.org',

  // 会议论文
  'openreview.net',
  'proceedings.neurips.cc',
  'proceedings.mlr.press',
  'aaai.org',
  'ijcai.org',
  'aclanthology.org',
  'openaccess.thecvf.com',

  // 学术搜索
  'semanticscholar.org',
  'researchgate.net',
  'academia.edu',
];

/**
 * 检查URL是否需要使用代理（基于CORS黑名单）
 *
 * @param url - PDF的URL
 * @returns 是否应该使用代理加载
 */
export function shouldUseProxy(url: string): boolean {
  if (!url) return false;

  try {
    const hostname = new URL(url).hostname.toLowerCase();

    return CORS_BLOCKED_DOMAINS.some(domain => {
      const lowerDomain = domain.toLowerCase();
      // 精确匹配或子域名匹配
      return hostname === lowerDomain || hostname.endsWith('.' + lowerDomain);
    });
  } catch {
    // URL解析失败，保守起见使用代理
    return false;
  }
}

/**
 * 检查URL是否为本地/相对路径（不需要CORS检查）
 *
 * @param url - PDF的URL
 * @returns 是否为本地路径
 */
export function isLocalUrl(url: string): boolean {
  if (!url) return false;

  // 相对路径或同源路径
  if (url.startsWith('/') || url.startsWith('./') || url.startsWith('../')) {
    return true;
  }

  try {
    const urlObj = new URL(url);
    // 同源检查
    return urlObj.origin === window.location.origin;
  } catch {
    return false;
  }
}

/**
 * 判断是否为绝对HTTP(S) URL
 */
export function isAbsoluteHttpUrl(url: string): boolean {
  return /^https?:\/\//i.test(url);
}
