from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import User


class AccountsAPITest(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser(
            email="owner@example.com",
            password="StrongPassword123!",
        )
        self.editor = User.objects.create_user(
            email="editor@example.com",
            password="StrongPassword123!",
            role=User.Role.EDITOR,
            is_pending_approval=False,
        )

    def test_reader_signup_and_login(self):
        signup_url = reverse("accounts-signup")
        response = self.client.post(
            signup_url,
            {
                "email": "reader@example.com",
                "password": "StrongPassword123!",
                "first_name": "Jane",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["role"], User.Role.READER)

        login_url = reverse("accounts-login")
        login_res = self.client.post(
            login_url,
            {"email": "reader@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertIn("access", login_res.data)
        self.assertIn("refresh", login_res.data)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_res.data['access']}")
        me_res = self.client.get(reverse("accounts-me"))
        self.assertEqual(me_res.status_code, status.HTTP_200_OK)
        self.assertEqual(me_res.data["data"]["email"], "reader@example.com")

    def test_staff_signup_requires_approval_before_login(self):
        staff_signup_url = reverse("accounts-staff-signup")
        res = self.client.post(
            staff_signup_url,
            {
                "email": "reporter@example.com",
                "password": "StrongPassword123!",
                "role": User.Role.REPORTER,
                "area": "Dhaka",
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res.data["data"]["is_pending_approval"])
        staff_id = res.data["data"]["id"]

        login_res = self.client.post(
            reverse("accounts-login"),
            {"email": "reporter@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_403_FORBIDDEN)

        # Editor cannot approve staff
        self.client.force_authenticate(user=self.editor)
        forbidden_res = self.client.post(reverse("accounts-approve-user", args=[staff_id]))
        self.assertEqual(forbidden_res.status_code, status.HTTP_403_FORBIDDEN)

        # Owner approves staff
        self.client.force_authenticate(user=self.owner)
        approve_res = self.client.post(reverse("accounts-approve-user", args=[staff_id]))
        self.assertEqual(approve_res.status_code, status.HTTP_200_OK)
        self.assertFalse(approve_res.data["data"]["is_pending_approval"])

        # Now reporter can log in
        self.client.force_authenticate(user=None)
        login_after = self.client.post(
            reverse("accounts-login"),
            {"email": "reporter@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_after.status_code, status.HTTP_200_OK)

    def test_owner_can_update_user_role(self):
        self.client.force_authenticate(user=self.owner)
        res = self.client.patch(
            reverse("accounts-update-role", args=[self.editor.id]),
            {"role": User.Role.EDITOR_IN_CHIEF},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["data"]["role"], User.Role.EDITOR_IN_CHIEF)
