import socket, time
for p in (9, 8082):
    t = time.time()
    try:
        s = socket.create_connection((chr(49)+chr(50)+chr(55)+chr(46)+chr(48)+chr(46)+chr(48)+chr(46)+chr(49), p), timeout=20); s.close(); r = chr(79)+chr(75)
    except Exception as e:
        r = type(e).__name__
    print(p, r, round(time.time() - t, 2), chr(115))