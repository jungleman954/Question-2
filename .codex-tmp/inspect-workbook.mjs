import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool'

const input = await FileBlob.load(process.argv[2])
const workbook = await SpreadsheetFile.importXlsx(input)

const sheets = await workbook.inspect({
  kind: 'sheet',
  include: 'id,name',
  maxChars: 12000,
})
console.log('SHEETS')
console.log(sheets.ndjson)

for (const sheet of workbook.worksheets.items) {
  const used = sheet.getUsedRange()
  console.log(`SHEET ${sheet.name} USED ${used?.address ?? 'none'}`)
  if (used) {
    const rows = Math.min(used.rowCount, 15)
    const cols = Math.min(used.columnCount, 20)
    const range = sheet.getRangeByIndexes(used.rowIndex, used.columnIndex, rows, cols)
    console.log(JSON.stringify(range.values))
  }
}
