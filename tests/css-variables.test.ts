import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { transform } from 'lightningcss';
import { expect, test } from 'vitest';

// A custom property that refers to itself is invalid, even through a fallback.
// The browser silently discarded the font stack when --font-sans did this.
function selfReferences(filename: string, code: Buffer) {
  const invalid = new Set<string>();
  let property: string | undefined;
  transform({
    filename,
    code,
    // Parse declarations inside Tailwind's @theme blocks too.
    customAtRules: { theme: { prelude: '*', body: 'style-block' } },
    visitor: {
      Declaration(declaration) {
        property = declaration.property === 'custom' ? declaration.value.name : undefined;
      },
      Variable({ name }) {
        if (property === name.ident) invalid.add(name.ident);
      },
      DeclarationExit() {
        property = undefined;
      },
    },
  });
  return [...invalid];
}

test('detects self-references in themes and fallbacks but ignores quoted text', () => {
  const css = Buffer.from(`
    @theme inline { --title: var(--title); --caption: var(--body); }
    :root { --size: var(--other, var(--size)); --sample: "var(--sample)"; }
  `);
  expect(selfReferences('fixture.css', css)).toEqual(['--title', '--size']);
});

const styles = ['app', 'components'].flatMap(dir =>
  readdirSync(dir, { recursive: true, withFileTypes: true })
    .filter(file => file.isFile() && file.name.endsWith('.css'))
    .map(file => join(file.parentPath, file.name)),
);

test.each(styles)('%s has no CSS variables that reference themselves', filename => {
  expect(selfReferences(filename, readFileSync(filename))).toEqual([]);
});
