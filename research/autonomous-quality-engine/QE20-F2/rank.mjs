// Local benchmark only. The trusted caller supplies a pinned copy before input starts.
import {createInterface} from 'node:readline'
import {pathToFileURL} from 'node:url'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
const bytes = readFileSync(process.argv[2])
if (createHash('sha256').update(bytes).digest('hex') !== process.argv[3]) throw Error('revision')
const {rankAuthorizedBM25} = await import(pathToFileURL(process.argv[2]).href)
const reader = createInterface({input:process.stdin, crlfDelay:Infinity})
for await(const line of reader) {
  const request = JSON.parse(line)
  if (request === null) {
    const cpu = process.cpuUsage()
    console.log(JSON.stringify({cpu: cpu.user+cpu.system, peak:process.resourceUsage().maxRSS*1024}))
    continue
  }
  const {chunks,question,limit} = request
  const original = JSON.stringify(chunks)
  const found = rankAuthorizedBM25(chunks, question, limit)
  console.log(JSON.stringify({intact:original===JSON.stringify(chunks) && found.every(c=>chunks.includes(c)),
                              found}))
}
