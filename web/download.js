// Derive the name from the local File even when the server is still on an older release.
const extensions = {
  'application/pdf': 'pdf',
  'application/zip': 'zip',
  'image/jpeg': 'jpg',
  'text/markdown': 'md',
  'text/html': 'html',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
  'application/vnd.openxmlformats-officedocument.presentationml.presentation': 'pptx',
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'xlsx'
};

const exportsByTool = {
  'pdf-to-word': ['docx'],
  'pdf-to-powerpoint': ['pptx'],
  'pdf-to-excel': ['xlsx'],
  'pdf-to-markdown': ['md'],
  'pdf-to-html': ['html'],
  'pdf-to-jpg': ['jpg','zip'],
  split: ['pdf','zip']
};

export async function readDownload(response, file, tool) {
  const type = response.headers.get('Content-Type')?.split(';')[0].toLowerCase();
  const ext = extensions[type];
  const invalid = new Error('Geçerli bir çıktı alınamadı. İşlemi tekrar deneyin.');
  if (!(exportsByTool[tool] || ['pdf']).includes(ext)) throw invalid;
  const blob = await response.blob();
  if (!blob.size && ext !== 'md') throw invalid;
  if (ext === 'pdf') {
    const start = await blob.slice(0,1024).text();
    const end = await blob.slice(-2048).text();
    if (!start.includes('%PDF-') || !end.includes('%%EOF')) throw invalid;
  }
  const stem = file.name.replace(/\.[^.]+$/, '') || 'belge';
  return {blob, name: stem + '.' + ext};
}
