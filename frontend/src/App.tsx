import { Route, Routes } from 'react-router'
import Footer from './components/Footer.tsx'
import { OPERATION } from './content/operation.ts'
import { PRIVACY } from './content/privacy.ts'
import { TERMS } from './content/terms.ts'
import AdminPage from './pages/AdminPage.tsx'
import AuthorPage from './pages/AuthorPage.tsx'
import BookPage from './pages/BookPage.tsx'
import DesignSheetPage from './pages/DesignSheetPage.tsx'
import ForumRedirectPage from './pages/ForumRedirectPage.tsx'
import LegalPage from './pages/LegalPage.tsx'
import LibraryPage from './pages/LibraryPage.tsx'
import LevelsPage from './pages/LevelsPage.tsx'
import ForumPostPage from './pages/ForumPostPage.tsx'
import MyPage from './pages/MyPage.tsx'
import MySentencesPage from './pages/MySentencesPage.tsx'
import NewPostPage from './pages/NewPostPage.tsx'
import NewStoryPage from './pages/NewStoryPage.tsx'
import NicknamePage from './pages/NicknamePage.tsx'
import NotFoundPage from './pages/NotFoundPage.tsx'
import NotificationsPage from './pages/NotificationsPage.tsx'
import ScoreHistoryPage from './pages/ScoreHistoryPage.tsx'
import SentenceReadPage from './pages/SentenceReadPage.tsx'
import StoryListPage from './pages/StoryListPage.tsx'

// 주소(URL)마다 보여줄 화면을 정함 (라우팅)
export default function App() {
  return (
    <>
        <Routes>
        <Route path="/" element={<StoryListPage />} />
        <Route path="/stories/new" element={<NewStoryPage />} />
        <Route path="/s/:sentenceId" element={<SentenceReadPage />} />
        {/* 커뮤니티는 읽기 화면의 한 칸이 됨 → 옛 주소는 그 탭으로 보냄 (2026-11-26) */}
        <Route path="/stories/:storyId/forum" element={<ForumRedirectPage />} />
        <Route path="/stories/:storyId/forum/new" element={<NewPostPage />} />
        <Route path="/forum/posts/:postId" element={<ForumPostPage />} />
        {/* 도서관 (D-107) — 책꽂이·펴내기 투표는 한 화면의 두 칸이라 주소도 ?tab= 하나로 */}
        <Route path="/library" element={<LibraryPage />} />
        <Route path="/library/books/:bookId" element={<BookPage />} />
        <Route path="/nickname" element={<NicknamePage />} />
        <Route path="/me" element={<MyPage />} />
        <Route path="/me/sentences" element={<MySentencesPage />} />
        <Route path="/me/score" element={<ScoreHistoryPage />} />
        {/* 알림 목록 — 오른쪽 위 종에서 들어옴 (6-10) */}
        <Route path="/notifications" element={<NotificationsPage />} />
        {/* 운영자 화면 (D-19). 운영자가 아니면 서버가 404로 답하므로 여기서는 길만 열어 둠 */}
        <Route path="/admin" element={<AdminPage />} />
        <Route path="/u/:nickname" element={<AuthorPage />} />
        {/* 단계 사다리 — 로그인하지 않아도 볼 수 있음 */}
        <Route path="/levels" element={<LevelsPage />} />
        {/* 디자인 체계 한 장 보기 — 만드는 사람용. 어디에서도 링크하지 않음 (design 가지) */}
        <Route path="/design" element={<DesignSheetPage />} />
        <Route path="/terms" element={<LegalPage doc={TERMS} />} />
        <Route path="/policy" element={<LegalPage doc={OPERATION} />} />
        <Route path="/privacy" element={<LegalPage doc={PRIVACY} />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
      {/* 어느 화면에서든 맨 아래에서 약관으로 갈 수 있게 */}
      <Footer />
    </>
  )
}
