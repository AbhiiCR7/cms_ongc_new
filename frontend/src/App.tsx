import { BrowserRouter, Route, Routes } from 'react-router'
import { AuthProvider } from '@/auth/AuthProvider'
import { RequireRole, RequireSignIn, RoleHome } from '@/auth/guards'
import { Layout } from '@/components/Layout'
import { Login } from '@/pages/Login'
import { Approvals, EmployeeHome, NotFound, Profile, Queue } from '@/pages/simple'
import { Users } from '@/pages/Users'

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
              <Route element={<RequireRole roles={['employee']} />}>
                <Route path="home" element={<EmployeeHome />} />
              </Route>
              <Route element={<RequireRole roles={['hardware_admin', 'software_admin']} />}>
                <Route path="queue" element={<Queue />} />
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
