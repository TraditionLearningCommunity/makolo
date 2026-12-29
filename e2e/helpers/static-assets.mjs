import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const manifestPath = resolve(process.env.DJANGO_STATIC_ROOT || 'staticfiles', 'staticfiles.json');
const paths = existsSync(manifestPath)
  ? JSON.parse(readFileSync(manifestPath, 'utf8')).paths
  : null;

// Production HTML uses the manifest filename; development can use the source.
export function staticAsset(page, path, scope = '') {
  const resolved = paths ? paths[path] : path;
  if (!resolved) throw new Error(`Missing static manifest entry: ${path}`);
  const attribute = path.endsWith('.js') ? 'script[src' : 'link[href';
  return page.locator(`${scope ? scope + ' ' : ''}${attribute}$="/static/${resolved}"]`);
}
