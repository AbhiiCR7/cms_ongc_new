import { BrowserRouter, Route, Routes } from 'react-router'
import { AuthProvider } from '@/auth/AuthProvider'
import { RequireRole, RequireSignIn, RoleHome } from '@/auth/guards'
import { Layout } from '@/components/Layout'
import { Login } from '@/pages/Login'
import { ComplaintDetail } from '@/pages/ComplaintDetail'
import { EmployeeHome } from '@/pages/EmployeeHome'
import { NewComplaint } from '@/pages/NewComplaint'
import { Approvals } from '@/pages/Approvals'
import { Assistant } from '@/pages/Assistant'
import { ContactUs } from '@/pages/Contact'
import { About, Docs } from '@/pages/Info'
import { Queue } from '@/pages/Queue'
import { Report } from '@/pages/Report'
import { SolutionDetail } from '@/pages/SolutionDetail'
import { SolutionNew } from '@/pages/SolutionNew'
import { Solutions } from '@/pages/Solutions'
import { NotFound, Profile } from '@/pages/simple'
import { Users } from '@/pages/Users'
import { KNOWLEDGE_VIEWERS, KNOWLEDGE_WRITERS, STAFF } from '@/lib/roles'

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route element={<RequireSignIn />}>
            <Route element={<Layout />}>
              <Route index element={<RoleHome />} />
              <Route path="profile" element={<Profile />} />
              <Route path="contact" element={<ContactUs />} />
              <Route path="about" element={<About />} />
              <Route path="docs" element={<Docs />} />
              <Route path="assistant" element={<Assistant />} />
              {/* Any signed-in user may try; the backend decides who sees it. */}
              <Route path="complaints/:id" element={<ComplaintDetail />} />
              <Route element={<RequireRole roles={['employee']} />}>
                <Route path="home" element={<EmployeeHome />} />
                <Route path="new" element={<NewComplaint />} />
              </Route>
              <Route element={<RequireRole roles={STAFF} />}>
                <Route path="queue" element={<Queue />} />
                <Route path="report" element={<Report />} />
              </Route>
              <Route element={<RequireRole roles={KNOWLEDGE_VIEWERS} />}>
                <Route path="solutions" element={<Solutions />} />
                <Route path="solutions/:id" element={<SolutionDetail />} />
              </Route>
              <Route element={<RequireRole roles={KNOWLEDGE_WRITERS} />}>
                <Route path="solutions/new" element={<SolutionNew />} />
              </Route>
              <Route element={<RequireRole roles={['approver']} />}>
                <Route path="approvals" element={<Approvals />} />
              </Route>
              <Route element={<RequireRole roles={['super_admin']} />}>
                <Route path="users" element={<Users />} />
              </Route>
            </Route>
          </Route>
          <Route path="*" element={<NotFound />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
