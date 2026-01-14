# Protocol sockets

Semester project with the goal to create a client server protocol.
The client and the server communicate using tcp sockets.

The server performs computational operations on arrays
provided by the client.  The operations supported include element-
wise multiplication, averaging, and matrix subtraction.  The details
of these operations are specified in later sections.  After the
server calculates the result, it sends the result back to the client.

For more information about the protocol read the [draft](./draft-zitonoulis-00.txt)

## How to run

Clone the project with the following command

```bash
git clone https://github.com/dimitriszitonoulis/protocol_sockets.git
```

Create 2 terminal windows

On the 1st one run:

```bash
python tcp_server_header.py
```

On the other run:

```bash
python tcp_client_header.py
```

> [!IMPORTANT]
> The server must run before the client

Check the `tcp_client_header.py` code to edit which operation
the client requests.
