# Checks that need a person

The automated tests cannot do these two. Use fake data only.

## A. A second computer (or phone) on the same network
1. On the server PC: `docker compose up -d`, then start the backend as usual.
2. Find the PC's address: `ipconfig`, line "IPv4 Address" (example 10.240.20.167).
3. Start the web page for the network: `cd frontend; npm run dev -- --host`
4. If Windows asks about the firewall, allow **Private networks** only.
5. On the second device open `http://<address>:5173`.
6. Check: sign in; raise a complaint with a photo; on the server PC sign in as the
   hardware admin and see the bell ring; download the photo; sign out.
7. Stop with Ctrl+C when finished (the page is visible to the network while it runs).

If the page does not open: the network may block devices from seeing each other
(common on guest or office Wi-Fi), or the firewall rule is missing. Ask IT.

## B. Screen reader (Windows Narrator, already installed)
Start and stop: `Ctrl + Windows + Enter`. Close your eyes or look away.
1. Sign in using only Tab, typing and Enter. Are both fields named?
2. Press Tab once on the home page: do you hear "Skip to content"?
3. Choose a menu item with Enter: is the new page's heading read?
4. Raise a complaint. Is every field named, and is the success message read?
5. Send an empty form. Is the error read?
6. Keep a page open while someone else changes your complaint. Is the notification read?

Write down anything silent, confusing or read twice.
