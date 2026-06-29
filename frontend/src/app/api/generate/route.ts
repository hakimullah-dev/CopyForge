import { NextRequest, NextResponse } from 'next/server'

const BACKEND = (process.env.COPYFORGE_BACKEND_URL ?? 'http://localhost:8000').replace(/\/$/, '')
const API_KEY = process.env.COPYFORGE_API_KEY ?? ''

export async function POST(req: NextRequest) {
  const body = await req.json()

  let res: Response
  try {
    res = await fetch(`${BACKEND}/v1/copy/sync`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-API-Key': API_KEY,
      },
      body: JSON.stringify(body),
    })
  } catch {
    return NextResponse.json(
      { detail: 'Could not reach the CopyForge backend. Is it running?' },
      { status: 502 },
    )
  }

  const data = await res.json()
  return NextResponse.json(data, { status: res.status })
}
