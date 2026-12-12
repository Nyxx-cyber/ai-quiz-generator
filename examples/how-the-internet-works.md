# How the internet works

## Addresses and packets

The internet is a network of networks that agree to exchange data using shared rules called protocols.
Every device on the internet has an IP address, a number that identifies where data should be delivered.
IPv4 addresses are 32 bits long, which allows roughly 4.3 billion unique addresses.
IPv6 was introduced because IPv4 addresses were running out; it uses 128-bit addresses.

Data is not sent as one large stream. It is broken into small chunks called packets, and each packet can take a different route to its destination.
A router is a device that reads the destination address of each packet and forwards it towards the next network.

## TCP and UDP

TCP is a protocol that guarantees data arrives complete and in the right order by numbering packets and resending any that are lost.
Before sending data, TCP sets up a connection with a three-way handshake.
UDP is a faster protocol that sends packets without checking that they arrive, which suits live video calls and online games.

## Names and the web

People remember names more easily than numbers, so the Domain Name System translates names like example.com into IP addresses.
DNS works like a phone book for the internet, and answers are cached so repeat lookups are quick.
HTTP is the protocol web browsers use to request pages from web servers.
HTTPS is HTTP with encryption provided by TLS, which stops other people on the network from reading or changing the data.
A web page usually loads many separate files, such as images, style sheets and scripts, and each one is a separate request.

## Speed

Latency is the time it takes for data to travel from one point to another, usually measured in milliseconds.
Bandwidth is the maximum amount of data that can be sent per second.
A content delivery network, or CDN, stores copies of popular files on servers close to users to reduce latency.
Undersea fibre-optic cables carry about 99% of intercontinental internet traffic.
