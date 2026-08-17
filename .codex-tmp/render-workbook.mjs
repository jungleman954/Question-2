import fs from 'node:fs/promises'
import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool'

const input = await FileBlob.load(process.argv[2])
const workbook = await SpreadsheetFile.importXlsx(input)
for (let index = 0; index < workbook.worksheets.items.length; index += 1) {
  const sheet = workbook.worksheets.items[index]
  const range = index === 0 ? 'A1:R18' : 'A7:P22'
  const preview = await workbook.render({ sheetName: sheet.name, range, scale: 1, format: 'png' })
  const path = `.codex-tmp/primary-sheet-${index + 1}.png`
  await fs.writeFile(path, new Uint8Array(await preview.arrayBuffer()))
  console.log(`${sheet.name}\t${path}`)
}
