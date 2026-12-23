# CCI Terminal WebSocket Protocol Contract

## 1. Overview
The CCI Terminal interface provides an authentic Hitachi Command Control Interface (HORCM) terminal session directly connecting host-side administration tools to the VSP 5600 storage array.

## 2. Connection Specification
- **Path**: `/ws/cci`
- **Protocol**: `ws://` or `wss://`
- **Subprotocol**: `cci-stream.v1`
- **Encoding**: UTF-8 stream

## 3. Client-to-Server Message Format
```json
{
  "type": "stdin",
  "data": "inqraid -CLI\n"
}
```
Or for discrete command execution:
```json
{
  "type": "exec",
  "cmd": "pairdisplay -g SI_GRP0 -d dev01"
}
```
Window resize events:
```json
{
  "type": "resize",
  "cols": 80,
  "rows": 24
}
```

## 4. Server-to-Client Message Format
```json
{
  "type": "stdout",
  "data": "HORCMINST=0  PORT=CL1-A  LDEV=00:00  SERIAL=900001  PROD=VSP 5600  REV=90-08-01\r\n"
}
```
```json
{
  "type": "stderr",
  "data": "horcmcmd: unknown command 'invalid_cmd'\r\n"
}
```
```json
{
  "type": "exit",
  "code": 0
}
```

## 5. Output Authenticity Rules
1. The terminal displays EXACTLY what the backend sends.
2. The frontend does NOT invent prompt strings, headers, command output lines, or exit codes.
3. Supported commands in backend:
   - `inqraid`
   - `pairdisplay`
   - `paircreate`
   - `pairsplit`
   - `pairresync`
   - `pairevtwait`
   - `horctakeover`
   - `raidcom`
4. Cross-view convergence:
   - When a state-mutating command completes (e.g. `pairsplit -g GRP0`), the backend fires a corresponding event on `/ws/events`, invalidating GUI queries so that Storage, Hardware, and Replication views automatically reflect the mutation.
