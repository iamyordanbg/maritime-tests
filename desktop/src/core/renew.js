'use strict';
/* Renewing without internet on this computer: the program shows a code, the website (opened on a phone) gives the reply.
   Same calculation as services/desktop_devices.py: reply_for. */
const crypto = require('node:crypto');

const ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
const CODE_LENGTH = 8;
const REPLY_LENGTH = 10;

const newCode = () => [...crypto.randomBytes(CODE_LENGTH)].map((b) => ALPHABET[b % 32]).join('');
const clean = (text) => [...String(text || '').toUpperCase()].filter((ch) => ALPHABET.includes(ch)).join('');

function replyFor(secret, code) {
  const digest = crypto.createHmac('sha256', Buffer.from(secret, 'hex')).update(`renew:${code}`).digest();
  return [...digest.subarray(0, REPLY_LENGTH)].map((b) => ALPHABET[b % 32]).join('');
}

const isReply = (secret, code, text) => clean(text) === replyFor(secret, code);

module.exports = { newCode, isReply, replyFor };
