import { BrowserRouter, HashRouter, Routes, Route } from 'react-router-dom';
import DemoBanner from './components/DemoBanner';
import Header from './components/Header';
import Footer from './components/Footer';
import HomePage from './pages/HomePage';
import BookListPage from './pages/BookListPage';
import BookDetailPage from './pages/BookDetailPage';
import AboutPage from './pages/AboutPage';
import { DEMO } from './lib/demo';

// The demo is on a host that only knows files, so its pages come after a # in the address.
const Router = DEMO ? HashRouter : BrowserRouter;

function App() {
  return (
    <Router>
      {DEMO && <DemoBanner />}
      <Header />
      <main className="container">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/books" element={<BookListPage />} />
          <Route path="/books/:bookId" element={<BookDetailPage />} />
          <Route path="/about" element={<AboutPage />} />
        </Routes>
      </main>
      <Footer />
    </Router>
  );
}

export default App;
