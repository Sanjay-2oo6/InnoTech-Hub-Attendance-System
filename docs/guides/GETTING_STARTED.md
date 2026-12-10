# 🚀 Getting Started with ITH Attendance Frontend

Welcome! This guide will help you run the application with a mock backend for testing.

## Prerequisites

- Node.js (v18 or higher)
- npm or yarn

## Quick Start (2 Steps!)

### Option A: Start Everything Together (Recommended)

```bash
# Start both mock API server AND frontend dev server
npm run dev:mock
```

This will start:
- 🔵 **Mock API Server** on http://localhost:8000
- 🟢 **Frontend App** on http://localhost:5173

Then open **http://localhost:5173** in your browser!

### Option B: Start Separately (More Control)

**Terminal 1 - Start Mock Backend:**
```bash
npm run mock-server
```

**Terminal 2 - Start Frontend:**
```bash
npm run dev
```

## 🔐 Demo Login Credentials

| Role   | Email                | Password |
|--------|---------------------|----------|
| **Admin**  | admin@example.com   | demo123  |
| **Member** | member@example.com  | demo123  |

## 📱 What You'll See

After logging in:

### As Admin (admin@example.com):
- ✅ Create and manage activities
- ✅ Assign volunteers to activities
- ✅ Review submissions
- ✅ Create activity templates
- ✅ Generate reports
- ✅ Manage all system data

### As Member (member@example.com):
- ✅ View assigned activities (2 assignments pre-loaded)
- ✅ Accept or decline assignments
- ✅ Submit progress updates
- ✅ Upload evidence photos/videos
- ✅ Track your volunteer hours

## 📊 Demo Data Included

The mock server comes pre-loaded with:

- **3 Activities:**
  - Community Cleanup Event (High Priority)
  - Food Bank Volunteer Drive (Medium Priority)
  - Safety Training Workshop (Urgent Priority)

- **2 Assignments** (for member@example.com):
  - 1 Pending assignment (needs accept/decline)
  - 1 Accepted assignment (ready to work on)

- **2 Activity Templates:**
  - Community Service Template
  - Training Session Template

## 🔧 Troubleshooting

### "Unable to reach server"

**Solution:**
1. Make sure the mock server is running on port 8000
2. Check that `.env` has: `VITE_API_BASE_URL=http://localhost:8000`
3. Restart the frontend: `Ctrl+C` then `npm run dev`

### Port 8000 already in use

**Solution:**
1. Kill the process on port 8000, or
2. Change the port in `mock-server/server.js` (line 10)
3. Update `.env` to match the new port
4. Restart both servers

### Frontend won't start

**Solution:**
```bash
# Clean install
rm -rf node_modules package-lock.json
npm install
npm run dev
```

### Tests failing

**Solution:**
```bash
# Run tests
npm run test

# Run with verbose output
npm run test:watch
```

## 🎯 Available Scripts

| Command | Description |
|---------|-------------|
| `npm run dev` | Start frontend only (Vite dev server) |
| `npm run dev:mock` | Start BOTH frontend and mock backend |
| `npm run mock-server` | Start mock API server only |
| `npm run build` | Build for production |
| `npm run test` | Run all tests |
| `npm run lint` | Check code quality |
| `npm run typecheck` | Check TypeScript |

## 📚 Next Steps

1. **Explore the App:**
   - Login as admin to create activities
   - Login as member to manage assignments
   - Try uploading evidence (photos)
   - Test offline capabilities

2. **Read the Documentation:**
   - Check `docs/` folder for detailed guides
   - See `ISSUE_RESOLUTION_COMPLETE.md` for recent updates
   - Review `mock-server/README.md` for API details

3. **Development:**
   - All tests passing: 247 tests ✅
   - ESLint: 0 errors ✅
   - TypeScript: 0 errors ✅
   - Ready for development!

## 🌟 Features to Test

- ✅ **User Authentication** - Login/logout with role-based access
- ✅ **Activity Management** - CRUD operations for activities
- ✅ **Assignment System** - Accept/decline/complete assignments
- ✅ **Template System** - Create activities from templates
- ✅ **Evidence Upload** - Photo/video evidence capture
- ✅ **Offline Support** - Works without internet (IndexedDB)
- ✅ **Progress Tracking** - Real-time activity progress
- ✅ **Error Boundaries** - Graceful error handling
- ✅ **Central Logging** - Production-safe logging

## 💡 Tips

- Use **Chrome DevTools** to test offline mode (Network tab → Offline)
- Check **Console** for any errors or warnings
- The mock server logs all API requests for debugging
- Hot reload is enabled - just save your changes!

## 🎉 Happy Testing!

If you encounter any issues, check:
1. Console logs in browser DevTools
2. Terminal output from both servers
3. Network tab in DevTools (check API requests)

---

**Need Help?**
- Check `issues.md` for known issues
- Review `SECURITY.md` for security guidelines
- See `mock-server/README.md` for API documentation
