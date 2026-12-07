import { BrowserRouter, Route, Routes } from 'react-router'
import { AuthProvider } from '@/auth/AuthProvider'
import { RequireRole, RequireSignIn, RoleHome } from '@/auth/guards'
import { Layout } from '@/components/Layout'
import { Login } from '@/pages/Login'
import { ComplaintDetail } from '@/pages/ComplaintDetail'
import { EmployeeHome } from '@/pages/EmployeeHome'
import { NewComplaint } from '@/pages/NewComplaint'
import { Queue } from '@/pages/Queue'
import { Report } from '@/pages/Report'
import { Approvals, NotFound, Profile } from '@/pages/simple'
import { Users } from '@/pages/Users'
import { STAFF } from '@/lib/roles'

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
