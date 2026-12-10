import {
  createHash,
  createHmac,
  randomBytes,
  timingSafeEqual,
} from "node:crypto";

export const sessionName = "satori_owner";
export const lifetime = 8 * 60 * 60;

export function equal(a: string, b: string) {
  const hash = (value: string) => createHash("sha256").update(value).digest();
  return timingSafeEqual(hash(a), hash(b));
}
function sign(value: string, secret: string) {
  return createHmac("sha256", secret)
    .update("owner-session:" + value)
    .digest("hex");
}
export function issueSession(secret: string) {
  const value =
    Math.floor(Date.now() / 1000 + lifetime) +
    "." +
    randomBytes(16).toString("hex");
  return value + "." + sign(value, secret);
}
export function validSession(token?: string) {
  const secret = process.env.WORKSPACE_PASSWORD;
  if (!secret)
    return (
      !process.env.RAILWAY_ENVIRONMENT_ID &&
      process.env.LOCAL_WORKSPACE_OWNER === "1"
    );
  if (!token || !/^\d{10}\.[0-9a-f]{32}\.[0-9a-f]{64}$/.test(token))
    return false;
  const [expires, nonce, signature] = token.split(".");
  return (
    Number(expires) > Date.now() / 1000 &&
    equal(signature, sign(expires + "." + nonce, secret))
  );
}
