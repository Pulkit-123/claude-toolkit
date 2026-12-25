package bugbutton

import java.util.Locale

/** Minimal pure-Kotlin JSON parser and serializer (no third-party or Android deps). */
internal object JsonCodec {
    private const val MAX_DEPTH = 64

    fun parse(input: String): Any? {
        val parser = Parser(input)
        parser.skipWs()
        val value = parser.readValue(0)
        parser.skipWs()
        if (!parser.eof()) {
            throw IllegalArgumentException("Unexpected trailing JSON characters at ${parser.pos}")
        }
        return value
    }

    fun stringify(value: Any?): String {
        val sb = StringBuilder()
        writeValue(value, sb, 0)
        return sb.toString()
    }

    private fun writeValue(value: Any?, sb: StringBuilder, depth: Int) {
        if (depth > MAX_DEPTH) {
            sb.append("\"[max-depth]\"")
            return
        }
        when (value) {
            null -> sb.append("null")
            is Boolean -> sb.append(value)
            is Number -> {
                val d = value.toDouble()
                sb.append(if (d.isFinite()) value.toString() else "null")
            }
            is String -> writeString(value, sb)
            is Map<*, *> -> writeObject(value, sb, depth)
            is Iterable<*> -> writeArray(value, sb, depth)
            else -> writeString(value.toString(), sb)
        }
    }

    private fun writeObject(map: Map<*, *>, sb: StringBuilder, depth: Int) {
        sb.append('{')
        var first = true
        for ((k, v) in map) {
            if (!first) sb.append(',')
            first = false
            writeString(k?.toString() ?: "null", sb)
            sb.append(':')
            writeValue(v, sb, depth + 1)
        }
        sb.append('}')
    }

    private fun writeArray(items: Iterable<*>, sb: StringBuilder, depth: Int) {
        sb.append('[')
        var first = true
        for (item in items) {
            if (!first) sb.append(',')
            first = false
            writeValue(item, sb, depth + 1)
        }
        sb.append(']')
    }

    private fun writeString(s: String, sb: StringBuilder) {
        sb.append('"')
        for (ch in s) {
            when (ch) {
                '"' -> sb.append("\\\"")
                '\\' -> sb.append("\\\\")
                '\b' -> sb.append("\\b")
                '\u000C' -> sb.append("\\f")
                '\n' -> sb.append("\\n")
                '\r' -> sb.append("\\r")
                '\t' -> sb.append("\\t")
                else -> if (ch.code < 0x20) {
                    sb.append(String.format(Locale.ROOT, "\\u%04x", ch.code))
                } else {
                    sb.append(ch)
                }
            }
        }
        sb.append('"')
    }

    private class Parser(private val src: String) {
        var pos: Int = 0

        fun eof(): Boolean = pos >= src.length

        fun skipWs() {
            while (pos < src.length && src[pos].isWhitespace()) pos += 1
        }

        fun readValue(depth: Int): Any? {
            if (depth > MAX_DEPTH) throw IllegalArgumentException("JSON nesting too deep")
            skipWs()
            if (eof()) throw IllegalArgumentException("Unexpected end of JSON")
            return when (src[pos]) {
                '{' -> readObject(depth)
                '[' -> readArray(depth)
                '"' -> readString()
                't' -> expectLiteral("true", true)
                'f' -> expectLiteral("false", false)
                'n' -> expectLiteral("null", null)
                else -> readNumber()
            }
        }

        private fun expectLiteral(lit: String, value: Any?): Any? {
            if (!src.startsWith(lit, pos)) {
                throw IllegalArgumentException("Invalid JSON token at $pos")
            }
            pos += lit.length
            return value
        }

        private fun readObject(depth: Int): MutableMap<String, Any?> {
            pos += 1
            val map = LinkedHashMap<String, Any?>()
            skipWs()
            if (peek('}')) {
                pos += 1
                return map
            }
            while (true) {
                skipWs()
                if (!peek('"')) throw IllegalArgumentException("Expected string key at $pos")
                val key = readString()
                skipWs()
                expectChar(':')
                map[key] = readValue(depth + 1)
                skipWs()
                if (peek('}')) {
                    pos += 1
                    return map
                }
                expectChar(',')
            }
        }

        private fun readArray(depth: Int): MutableList<Any?> {
            pos += 1
            val list = ArrayList<Any?>()
            skipWs()
            if (peek(']')) {
                pos += 1
                return list
            }
            while (true) {
                list.add(readValue(depth + 1))
                skipWs()
                if (peek(']')) {
                    pos += 1
                    return list
                }
                expectChar(',')
            }
        }

        private fun readString(): String {
            expectChar('"')
            val sb = StringBuilder()
            while (pos < src.length) {
                val ch = src[pos++]
                if (ch == '"') return sb.toString()
                if (ch == '\\') sb.append(readEscape()) else sb.append(ch)
            }
            throw IllegalArgumentException("Unterminated JSON string")
        }

        private fun readEscape(): Char {
            if (eof()) throw IllegalArgumentException("Unterminated escape sequence")
            return when (val esc = src[pos++]) {
                '"', '\\', '/' -> esc
                'b' -> '\b'
                'f' -> '\u000C'
                'n' -> '\n'
                'r' -> '\r'
                't' -> '\t'
                'u' -> readUnicodeEscape()
                else -> throw IllegalArgumentException("Invalid escape \\$esc")
            }
        }

        private fun readUnicodeEscape(): Char {
            if (pos + 4 > src.length) throw IllegalArgumentException("Short unicode escape")
            val hex = src.substring(pos, pos + 4)
            pos += 4
            return hex.toInt(16).toChar()
        }

        private fun readNumber(): Number {
            val start = pos
            while (pos < src.length && src[pos] in "0123456789+-.eE") pos += 1
            val token = src.substring(start, pos)
            if (!JSON_NUMBER_RE.matches(token)) {
                throw IllegalArgumentException("Invalid number at $start")
            }
            return if (token.any { it == '.' || it == 'e' || it == 'E' }) {
                token.toDouble()
            } else {
                token.toLongOrNull() ?: token.toDouble()
            }
        }

        private companion object {
            val JSON_NUMBER_RE = Regex("^-?(?:0|[1-9]\\d*)(?:\\.\\d+)?(?:[eE][+-]?\\d+)?$")
        }

        private fun peek(expected: Char): Boolean = pos < src.length && src[pos] == expected

        private fun expectChar(expected: Char) {
            if (!peek(expected)) {
                throw IllegalArgumentException("Expected '$expected' at $pos")
            }
            pos += 1
        }
    }
}
