"""Unix-"compress"-Format (LZW, Kennung 1F 9D).

PTC Creo packt einzelne Abschnitte seiner Dateien in diesem alten Format.
Python bringt dafuer nichts mit, deshalb hier ein eigener Entpacker
(und ein Packer, der nur fuer den Selbsttest gebraucht wird).
"""

MAGIC = b"\x1f\x9d"


def _naechste_gruppe(bitpos: int, gruppen_start: int, n_bits: int) -> int:
    """compress liest Codes in Gruppen zu n_bits Bytes. Beim Wechsel der
    Codebreite wird der Rest der angefangenen Gruppe uebersprungen."""
    gruppe = n_bits * 8
    benutzt = bitpos - gruppen_start
    if benutzt % gruppe:
        bitpos += gruppe - (benutzt % gruppe)
    return bitpos


def entpacken(data: bytes, max_ausgabe: int = 256 * 1024 * 1024) -> bytes:
    if len(data) < 3 or data[:2] != MAGIC:
        raise ValueError("keine LZW-Daten (1F 9D fehlt)")
    flags = data[2]
    maxbits = flags & 0x1F
    blockmodus = bool(flags & 0x80)
    if not 9 <= maxbits <= 16:
        raise ValueError("ungueltige Codebreite %d" % maxbits)

    bits = data[3:]
    gesamt = len(bits) * 8
    bitpos = 0
    gruppen_start = 0
    n_bits = 9
    maxcode = (1 << n_bits) - 1
    groesste = 1 << maxbits
    frei = 257 if blockmodus else 256
    prefix = [0] * groesste
    suffix = bytearray(range(256)) + bytearray(groesste - 256)
    aus = bytearray()
    alt = -1
    letztes = 0

    def lies():
        nonlocal bitpos
        if bitpos + n_bits > gesamt:
            return None
        i = bitpos >> 3
        wert = int.from_bytes(bits[i:i + 3], "little")
        code = (wert >> (bitpos & 7)) & ((1 << n_bits) - 1)
        bitpos += n_bits
        return code

    while True:
        if frei > maxcode and n_bits < maxbits:
            bitpos = _naechste_gruppe(bitpos, gruppen_start, n_bits)
            gruppen_start = bitpos
            n_bits += 1
            maxcode = (1 << n_bits) - 1
        code = lies()
        if code is None:
            break
        if alt == -1:
            if code >= 256:
                raise ValueError("ungueltiger erster Code")
            alt = letztes = code
            aus.append(code)
            continue
        if code == 256 and blockmodus:
            bitpos = _naechste_gruppe(bitpos, gruppen_start, n_bits)
            gruppen_start = bitpos
            n_bits = 9
            maxcode = (1 << n_bits) - 1
            frei = 256
            code = lies()
            if code is None:
                break
            alt = letztes = code
            aus.append(code)
            continue
        eingang = code
        stapel = bytearray()
        if code >= frei:
            if code > frei:
                break  # beschaedigte Daten: bisheriges Ergebnis behalten
            stapel.append(letztes)
            code = alt
        while code >= 256:
            stapel.append(suffix[code])
            code = prefix[code]
        letztes = suffix[code]
        stapel.append(letztes)
        stapel.reverse()
        aus += stapel
        if len(aus) > max_ausgabe:
            raise ValueError("entpackte Daten zu gross")
        if frei < groesste:
            prefix[frei] = alt
            suffix[frei] = letztes
            frei += 1
        alt = eingang
    return bytes(aus)


def packen(data: bytes, maxbits: int = 16) -> bytes:
    """Packt im selben Format wie Creo (ohne Blockmodus). Nur fuer Tests."""
    aus = bytearray(MAGIC + bytes([maxbits]))
    if not data:
        return bytes(aus)
    tabelle = {bytes([i]): i for i in range(256)}
    frei = 256
    n_bits = 9
    maxcode = (1 << n_bits) - 1
    groesste = 1 << maxbits
    akku = 0
    akku_bits = 0
    geschrieben_bits = 0
    gruppen_start = 0
    puffer = bytearray()

    def schreibe(code):
        nonlocal akku, akku_bits, geschrieben_bits
        akku |= code << akku_bits
        akku_bits += n_bits
        geschrieben_bits += n_bits
        while akku_bits >= 8:
            puffer.append(akku & 0xFF)
            akku >>= 8
            akku_bits -= 8

    def gruppe_auffuellen():
        nonlocal akku, akku_bits, geschrieben_bits, gruppen_start
        ziel = _naechste_gruppe(geschrieben_bits, gruppen_start, n_bits)
        while geschrieben_bits < ziel:
            schritt = min(8, ziel - geschrieben_bits)
            akku_bits += schritt
            geschrieben_bits += schritt
            while akku_bits >= 8:
                puffer.append(akku & 0xFF)
                akku >>= 8
                akku_bits -= 8
        gruppen_start = geschrieben_bits

    w = bytes([data[0]])
    for b in data[1:]:
        wc = w + bytes([b])
        if wc in tabelle:
            w = wc
            continue
        schreibe(tabelle[w])
        if frei < groesste:
            tabelle[wc] = frei
            frei += 1
            if frei > maxcode + 1 and n_bits < maxbits:
                gruppe_auffuellen()
                n_bits += 1
                maxcode = (1 << n_bits) - 1
        w = bytes([b])
    schreibe(tabelle[w])
    if akku_bits:
        puffer.append(akku & 0xFF)
    aus += puffer
    return bytes(aus)
