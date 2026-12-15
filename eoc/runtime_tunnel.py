"""Framed byte transport for one isolated browser. Neither peer chooses a destination."""

import select
import socket
import struct
import sys

BLOCK = 65536


def pump(reader, writer, listener=None):
    peers = {}
    serial = 0

    def receive(size):
        data = bytearray()
        while len(data) < size:
            chunk = reader.read1(size - len(data))
            if not chunk:
                break
            data.extend(chunk)
        return data

    def close(key):
        peer = peers.pop(key, None)
        if peer:
            peer.close()

    def send(key, payload=b""):
        writer.write(struct.pack("!II", key, len(payload)) + payload)
        writer.flush()

    try:
        while True:
            sockets = {peer: number for number, peer in peers.items()}
            waiting = [reader, *sockets]
            if listener:
                waiting.append(listener)
            active = select.select(waiting, [], [], 120)[0]
            if not active:
                return
            for sock in active:
                if sock is listener:
                    connection, _ = listener.accept()
                    if len(peers) >= 32:
                        connection.close()
                        continue
                    connection.settimeout(10)
                    serial += 1
                    peers[serial] = connection
                elif sock is reader:
                    header = receive(8)
                    if not header or len(header) != 8:
                        return
                    key, size = struct.unpack("!II", header)
                    if size > BLOCK:
                        return
                    if not size:
                        close(key)
                        continue
                    chunk = receive(size)
                    if len(chunk) != size:
                        return
                    try:
                        if key not in peers and listener is None and len(peers) < 32:
                            peers[key] = socket.create_connection(("127.0.0.1", 8069), 6)
                        if key in peers:
                            peers[key].sendall(chunk)
                        else:
                            send(key)
                    except OSError:
                        close(key)
                        send(key)
                else:
                    key = sockets[sock]
                    if key not in peers:
                        continue
                    try:
                        chunk = sock.recv(BLOCK)
                    except OSError:
                        chunk = b""
                    send(key, chunk)
                    if not chunk:
                        close(key)
    finally:
        for connection in peers.values():
            connection.close()


if __name__ == "__main__":
    pump(sys.stdin.buffer, sys.stdout.buffer)
