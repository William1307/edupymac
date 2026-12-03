from edupymac.backend.protocol import decode_lines, encode


def test_encode_is_one_newline_terminated_utf8_line():
    data = encode({"ev": "output", "text": "été"})
    assert data.endswith(b"\n")
    assert data.count(b"\n") == 1
    assert "été".encode() in data  # not ASCII-escaped


def test_round_trip_non_ascii():
    msg = {"ev": "output", "stream": "stdout", "text": "é ê ç\nsecond line"}
    msgs, rest = decode_lines(encode(msg))
    assert msgs == [msg]
    assert rest == b""


def test_partial_line_is_kept_until_complete():
    data = encode({"cmd": "exec", "code": "ça"})
    cut = len(data) - 5
    msgs, rest = decode_lines(data[:cut])
    assert msgs == []
    msgs, rest = decode_lines(rest + data[cut:])
    assert msgs == [{"cmd": "exec", "code": "ça"}]
    assert rest == b""


def test_split_inside_multibyte_character():
    data = encode({"text": "é"})
    i = data.index("é".encode()) + 1  # between the two bytes of é
    msgs, rest = decode_lines(data[:i])
    assert msgs == []
    msgs, rest = decode_lines(rest + data[i:])
    assert msgs == [{"text": "é"}]


def test_several_messages_in_one_chunk():
    data = encode({"a": 1}) + encode({"b": 2}) + b'{"c"'
    msgs, rest = decode_lines(data)
    assert msgs == [{"a": 1}, {"b": 2}]
    assert rest == b'{"c"'
