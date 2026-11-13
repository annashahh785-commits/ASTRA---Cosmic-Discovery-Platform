ASTRA FRONTEND — NASA/ESA-INSPIRED SCIENTIFIC INTERFACE

Files:
- index.html: page structure and navigation
- styles.css: visual system, layouts, responsive styles
- api.js: FastAPI connection adapter
- app.js: page navigation, discovery feed, investigation chat, events reference, learning quiz

INSTALLATION
1. Back up your current frontend-claude folder.
2. Copy these four code files into your existing frontend-claude folder, replacing the old files.
3. Start the backend from the ASTRA project root in a separate terminal:
   python -m uvicorn app.main:app --reload
4. Start the frontend from the frontend-claude folder:
   python -m http.server 5501
5. Open http://127.0.0.1:5501/

BACKEND CONTRACT
GET  http://127.0.0.1:8000/discover?source=all&limit=12
POST http://127.0.0.1:8000/chat
JSON body: {"question":"What evidence supports dark matter?"}

IMPORTANT INTEGRATION NOTES
- The frontend expects discovery records to contain title, description, image_url, source, date, and optionally source_url/image_credit.
- Your current DiscoverySchema may not include title. Add title: str to app/schemas/discovery.py if it is still missing.
- Add FastAPI CORS middleware to allow http://127.0.0.1:5501 and http://localhost:5501.
- Chat responses may contain answer plus sources or evidence.
- AI investigation requires a working backend, a valid OpenAI API key, and indexed scientific documents.
- Sky-event dates are approximate annual reference windows, not a live astronomy events API.
- NASA/ESA imagery and Google Fonts require internet access. Image URLs are illustrative NASA/ESA image archive references; verify attribution and availability before public deployment.
- This is a student prototype, not a production scientific authority. Verify scientific claims at the original source.
