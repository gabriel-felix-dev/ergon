import { WorkerEntrypoint } from 'cloudflare:workers'
import { connect } from 'cloudflare:sockets'

const encoder = new TextEncoder()

class SmtpSession {
  constructor(socket) {
    this.socket = socket
    this.reader = socket.readable.getReader()
    this.writer = socket.writable.getWriter()
    this.decoder = new TextDecoder()
    this.buffer = ''
  }

  async line() {
    for (;;) {
      const end = this.buffer.indexOf('\n')
      if (end !== -1) {
        const line = this.buffer.slice(0, end).replace(/\r$/, '')
        this.buffer = this.buffer.slice(end + 1)
        return line
      }
      const { value, done } = await this.reader.read()
      if (done) throw new Error('SMTP connection closed')
      this.buffer += this.decoder.decode(value, { stream: true })
      if (this.buffer.length > 32768) throw new Error('SMTP reply too long')
    }
  }

  async reply() {
    let line = await this.line()
    if (!/^\d{3}[- ]/.test(line)) throw new Error('Invalid SMTP reply')
    const code = Number(line.slice(0, 3))
    while (line[3] === '-') {
      line = await this.line()
      if (Number(line.slice(0, 3)) !== code || !/^\d{3}[- ]/.test(line)) {
        throw new Error('Invalid multiline SMTP reply')
      }
    }
    return code
  }

  async command(text) {
    await this.writer.write(encoder.encode(`${text}\r\n`))
    return this.reply()
  }

  async upgradeTls() {
    this.reader.releaseLock()
    this.writer.releaseLock()
    this.socket = this.socket.startTls()
    await this.socket.opened
    this.reader = this.socket.readable.getReader()
    this.writer = this.socket.writable.getWriter()
    this.decoder = new TextDecoder()
    this.buffer = ''
  }

  async close() {
    this.reader.releaseLock()
    this.writer.releaseLock()
    await this.socket.close()
  }
}

function expect(actual, expected, stage) {
  if (actual !== expected) throw new Error(`${stage}: SMTP ${actual}`)
}

function mailAddress(value) {
  if (typeof value !== 'string' || !/^[^\s<>@\r\n]+@[^\s<>@\r\n]+$/.test(value)) {
    throw new Error('Invalid email address')
  }
  return value
}

function base64(value) {
  return btoa(String.fromCharCode(...encoder.encode(value)))
}

function message(from, to, subject, body) {
  if (typeof subject !== 'string' || /[\r\n]/.test(subject)) throw new Error('Invalid subject')
  if (typeof body !== 'string' || body.length > 10000) throw new Error('Invalid body')
  const encodedSubject = `=?UTF-8?B?${base64(subject)}?=`
  const safeBody = body.replace(/\r?\n/g, '\n').split('\n')
    .map(line => line.startsWith('.') ? `.${line}` : line).join('\r\n')
  return `From: <${from}>\r\nTo: <${to}>\r\nSubject: ${encodedSubject}\r\n` +
    `MIME-Version: 1.0\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n${safeBody}\r\n.\r\n`
}

async function sendSmtp(env, to, subject, body) {
  const from = mailAddress(env.MAIL_DEFAULT_SENDER)
  const target = mailAddress(to)
  if (Number(env.MAIL_PORT) !== 587) throw new Error('Mailer requires port 587')
  const payload = message(from, target, subject, body)
  const socket = connect(
    { hostname: env.MAIL_SERVER, port: 587 },
    { secureTransport: 'starttls' },
  )
  const smtp = new SmtpSession(socket)
  let stage = 'greeting'
  try {
    await socket.opened
    expect(await smtp.reply(), 220, stage)
    stage = 'EHLO'
    expect(await smtp.command('EHLO ergon.local'), 250, stage)
    stage = 'STARTTLS'
    expect(await smtp.command('STARTTLS'), 220, stage)
    await smtp.upgradeTls()
    stage = 'EHLO after TLS'
    expect(await smtp.command('EHLO ergon.local'), 250, stage)
    stage = 'authentication'
    const credentials = base64(`\0${env.MAIL_USERNAME}\0${env.MAIL_PASSWORD}`)
    let reply = await smtp.command(`AUTH PLAIN ${credentials}`)
    if (reply === 334) reply = await smtp.command(credentials)
    expect(reply, 235, stage)
    stage = 'sender'
    expect(await smtp.command(`MAIL FROM:<${from}>`), 250, stage)
    stage = 'recipient'
    reply = await smtp.command(`RCPT TO:<${target}>`)
    if (reply !== 250 && reply !== 251) throw new Error(`${stage}: SMTP ${reply}`)
    stage = 'DATA'
    expect(await smtp.command('DATA'), 354, stage)
    await smtp.writer.write(encoder.encode(payload))
    expect(await smtp.reply(), 250, stage)
  } catch (error) {
    console.error(`SMTP failure at ${stage}: ${error.name}: ${error.message}`)
    throw new Error('Email delivery failed')
  } finally {
    try { await smtp.close() } catch {}
  }
}

export default class Mailer extends WorkerEntrypoint {
  async fetch() {
    return new Response(null, { status: 404 })
  }

  async sendEmail(to, subject, body) {
    await sendSmtp(this.env, to, subject, body)
    return true
  }
}
