"""A book kept on the other machine (`<name> peer:<machine> <place> -`), read and written from this one: the call is carried to that machine's backend, which runs the same door.

`relay_route.py` is the one place a door gives a call up (`RelayRequired`, raised where a door chooses its book by name), `relay_send.py` carries it, `relay_take.py` is
the other end, `relay_join.py` joins the answers of the doors that read several books.
"""
